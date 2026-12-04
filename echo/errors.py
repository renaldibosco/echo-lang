"""Errors that explain themselves."""


class EchoError(Exception):
    def __init__(self, message, line=None, hint=None, incomplete=False):
        super().__init__(message)
        self.message = message
        self.line = line
        self.hint = hint
        self.incomplete = incomplete   # parser hit end-of-file inside a block (REPL uses this)


def format_error(err, source=None, filename="<input>"):
    where = f"{filename}, line {err.line}" if err.line else filename
    out = [f"Echo error in {where}"]
    if source is not None and err.line:
        lines = source.splitlines()
        if 1 <= err.line <= len(lines):
            out.append(f"    {err.line} | {lines[err.line - 1].strip()}")
    out.append(f"  {err.message}")
    if err.hint:
        out.append(f"  Hint: {err.hint}")
    return "\n".join(out)
