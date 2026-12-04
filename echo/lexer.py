"""Stage 1: turn source text into tokens (words, numbers, text, symbols)."""
import os
import re
from collections import namedtuple
from .errors import EchoError

Token = namedtuple("Token", "kind value line col")

# Words that start statements or act as operators/values. They cannot be used as names.
RESERVED = {
    "show", "let", "set", "ask", "when", "otherwise", "end",
    "repeat", "while", "for", "define", "give", "stop", "skip", "try", "fail",
    "use", "and", "or", "not", "is", "yes", "no", "nothing",
    "unless", "blueprint",
}

# Your own words, loaded from my_words.txt:  ciao = exit   means "ciao" now works like "exit".
ALIASES = {}
_NAME_ONLY = re.compile(r"[A-Za-z_][A-Za-z_0-9]*$")


def load_words(path):
    """Read a words file. Returns a list of problems (empty when everything is fine)."""
    problems = []
    try:
        with open(path, encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
    except OSError:
        return problems
    for n, raw in enumerate(lines, 1):
        text = raw.split("#", 1)[0].strip()
        if not text:
            continue
        if "=" not in text:
            problems.append(f"{os.path.basename(path)} line {n}: write it like   new_word = old_word")
            continue
        new, old = (part.strip() for part in text.split("=", 1))
        if not _NAME_ONLY.match(new) or not _NAME_ONLY.match(old):
            problems.append(f"{os.path.basename(path)} line {n}: use single words only (letters, numbers, _)")
        elif new in RESERVED:
            problems.append(f'{os.path.basename(path)} line {n}: "{new}" is already an Echo word, pick another name')
        else:
            ALIASES[new] = old
    return problems


_TOKEN = re.compile(r"""
    (?P<NUM>\d+(?:\.\d+)?)
  | (?P<NAME>[A-Za-z_][A-Za-z_0-9]*)
  | (?P<OP><=|>=|==|!=|[-+*/%^()\[\]{},.:<>])
  | (?P<COMMENT>\#[^\n]*)
  | (?P<SPACE>[ \t\r]+)
  | (?P<NEWLINE>\n)
  | (?P<BAD>.)
""", re.X)


def _scan_string(src, i, line):
    """src[i] is an opening quote. Return the index just after the closing quote.
    Quotes inside {...} belong to the expression, so "{upper("hi")}" works."""
    j, depth = i + 1, 0
    while j < len(src):
        c = src[j]
        if c == "\\":
            j += 2
            continue
        if depth == 0:
            if c == '"':
                return j + 1
            if c == "{":
                depth = 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == '"':
            j = _scan_string(src, j, line)
            continue
        j += 1
    raise EchoError('This text is never closed: the closing " is missing.', line,
                    'If the text contains a { that is not an expression, write \\{ instead.')


def tokenize(source, first_line=1):
    tokens = []
    line = first_line
    line_start = 0
    at_line_start = True
    pos = 0
    while pos < len(source):
        if source[pos] == '"':
            end = _scan_string(source, pos, line)
            body = source[pos + 1:end - 1]
            tokens.append(Token("STR", body, line, pos - line_start + 1))
            at_line_start = False
            nl = body.count("\n")
            if nl:
                line += nl
                line_start = pos + 1 + body.rfind("\n") + 1
            pos = end
            continue
        m = _TOKEN.match(source, pos)
        kind, text = m.lastgroup, m.group()
        if kind == "NAME":
            text = ALIASES.get(text, text)
        col = pos - line_start + 1
        pos = m.end()
        if kind == "SPACE" or kind == "COMMENT":
            continue
        if kind == "NEWLINE":
            tokens.append(Token("NEWLINE", "\n", line, col))
            line += 1
            line_start = pos
            at_line_start = True
            continue
        if kind == "NAME" and text == "note" and at_line_start:
            nl = source.find("\n", pos)           # 'note' starts a comment line
            pos = len(source) if nl == -1 else nl
            continue
        at_line_start = False
        if kind == "BAD":
            raise EchoError(f'I do not understand the character "{text}".', line)
        if kind == "NUM":
            value = float(text) if "." in text else int(text)
            tokens.append(Token("NUM", value, line, col))
        else:
            tokens.append(Token(kind, text, line, col))
    tokens.append(Token("NEWLINE", "\n", line, 0))
    tokens.append(Token("EOF", "", line, 0))
    return tokens
