"""Command line: run files, start the REPL, or peek inside the language."""
import os
import pprint
import sys
import threading

from . import __version__
from .errors import EchoError, format_error
from .interpreter import Interpreter, fmt
from .lexer import ALIASES, load_words, tokenize
from .parser import parse

HELP = f"""Echo {__version__} - a small language with English-like words, made for biology

  ec                 start the interactive REPL
  ec file.echo       run a program
  ec -e "show 1+1"   run one line of code
  ec --tokens file   show how your code is split into tokens (stage 1)
  ec --ast file      show the syntax tree (stage 2)
  ec --check file    check for mistakes without running
  ec --version
"""


HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_my_words(extra_dir=None):
    """my_words.txt next to ec.py applies everywhere; one next to your program adds to it."""
    folders = [HERE] + ([extra_dir] if extra_dir and os.path.abspath(extra_dir) != HERE else [])
    for folder in folders:
        for problem in load_words(os.path.join(folder, "my_words.txt")):
            print("Echo words:", problem, file=sys.stderr)


def run_file(path, interp=None):
    try:
        with open(path, encoding="utf-8-sig") as f:
            source = f.read()
    except OSError as e:
        print(f"Echo: cannot read {path}: {e.strerror}", file=sys.stderr)
        return 2
    load_my_words(os.path.dirname(os.path.abspath(path)))
    interp = interp or Interpreter(base_dir=os.path.dirname(os.path.abspath(path)))
    try:
        interp.run(parse(source))
    except EchoError as e:
        sys.stdout.flush()
        print(format_error(e, source, os.path.basename(path)), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130
    return 0


def repl():
    load_my_words()
    interp = Interpreter()
    print(f"Echo {__version__}  -  type code, or 'exit' to quit. Blocks end with 'end'.")
    buffer = ""
    while True:
        try:
            line = input("... " if buffer else "echo> ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not buffer and ALIASES.get(line.strip(), line.strip()) in ("exit", "quit"):
            return 0
        buffer += line + "\n"
        try:
            program = parse(buffer)
        except EchoError as e:
            if e.incomplete:
                continue                       # wait for the rest of the block
            print(format_error(e, buffer, "repl"))
            buffer = ""
            continue
        try:
            interp.run(program, echo_values=True)
        except EchoError as e:
            print(format_error(e, buffer, "repl"))
        except KeyboardInterrupt:
            print("Stopped.")
        buffer = ""


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if not args:
        return repl()
    if args[0] in ("-h", "--help"):
        print(HELP); return 0
    if args[0] in ("-v", "--version"):
        print(f"Echo {__version__}"); return 0
    load_my_words()
    if args[0] == "-e" and len(args) > 1:
        interp = Interpreter()
        try:
            interp.run(parse(args[1]))
            return 0
        except EchoError as e:
            print(format_error(e, args[1], "-e"), file=sys.stderr)
            return 1
    if args[0] in ("--tokens", "--ast", "--check") and len(args) > 1:
        try:
            source = open(args[1], encoding="utf-8-sig").read()
            if args[0] == "--tokens":
                for t in tokenize(source):
                    if t.kind != "NEWLINE":
                        print(f"line {t.line:<3} {t.kind:<6} {t.value!r}")
            elif args[0] == "--ast":
                pprint.pprint(parse(source), width=100)
            else:
                parse(source)
                print("No mistakes found.")
            return 0
        except EchoError as e:
            print(format_error(e, source, os.path.basename(args[1])), file=sys.stderr)
            return 1
        except OSError as e:
            print(f"Echo: cannot read {args[1]}: {e.strerror}", file=sys.stderr)
            return 2
    return run_file(args[0])


def run_main():
    """Run in a thread with a big stack so deep recursion in Echo programs works."""
    result = {}
    sys.setrecursionlimit(60000)
    try:
        threading.stack_size(256 * 1024 * 1024)
    except (ValueError, RuntimeError):
        pass
    def work():
        try:
            result["code"] = main()
        except SystemExit as e:                  # exit(...) inside an Echo program
            sys.stdout.flush()
            result["code"] = e.code if isinstance(e.code, int) else 0
    t = threading.Thread(target=work)
    t.start()
    t.join()
    return result.get("code", 1)
