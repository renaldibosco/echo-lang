"""Launcher:  python ec.py file.echo

  ec file.echo              run on the bytecode VM (fast, default since 0.3)
  ec --tree file.echo       run on the old tree-walking interpreter
  ec --bytecode file.echo   show the compiled instructions
"""
import sys
from echo.cli import run_main

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--bytecode" and len(args) > 1:
        from echo.parser import parse
        from echo.vm import Compiler, disassemble
        from echo.errors import EchoError, format_error
        source = open(args[1], encoding="utf-8-sig").read()
        try:
            disassemble(Compiler().compile(parse(source)), sys.stdout)
        except EchoError as e:
            print(format_error(e, source, args[1]), file=sys.stderr)
            sys.exit(1)
        sys.exit(0)
    if args and args[0] == "--tree":
        del sys.argv[1]
    else:
        from echo import vm
        vm.enable()
    sys.exit(run_main())
