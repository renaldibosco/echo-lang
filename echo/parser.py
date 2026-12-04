"""Stage 2: turn tokens into a tree (the AST) that shows structure and priority.

Every tree node is a tuple: (kind, line, ...details).
"""
from .errors import EchoError
from .lexer import tokenize, RESERVED

_ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "{": "{", "}": "}"}


class Parser:
    def __init__(self, tokens):
        self.toks = tokens
        self.i = 0
        self.open_lines = []      # lines of the statements being parsed (to report unclosed blocks)

    # ---- helpers -------------------------------------------------------
    def peek(self, k=0):
        return self.toks[min(self.i + k, len(self.toks) - 1)]

    def next(self):
        t = self.peek()
        if t.kind != "EOF":
            self.i += 1
        return t

    def is_op(self, *ops, k=0):
        t = self.peek(k)
        return t.kind == "OP" and t.value in ops

    def is_word(self, *words, k=0):
        t = self.peek(k)
        return t.kind == "NAME" and t.value in words

    def err(self, msg, tok=None, hint=None, incomplete=False):
        tok = tok or self.peek()
        return EchoError(msg, tok.line, hint, incomplete)

    def skip_nl(self):
        while self.peek().kind == "NEWLINE":
            self.i += 1

    def expect_word(self, word, what=None):
        if not self.is_word(word):
            t = self.peek()
            found = "the end of the line" if t.kind in ("NEWLINE", "EOF") else f'"{t.value}"'
            raise self.err(f'I expected "{word}"{(" " + what) if what else ""} but found {found}.')
        return self.next()

    def expect_op(self, op, what=None):
        if not self.is_op(op):
            t = self.peek()
            found = "the end of the line" if t.kind in ("NEWLINE", "EOF") else f'"{t.value}"'
            raise self.err(f'I expected "{op}"{(" " + what) if what else ""} but found {found}.')
        return self.next()

    def end_stmt(self):
        t = self.peek()
        if t.kind not in ("NEWLINE", "EOF"):
            raise self.err(f'I did not expect "{t.value}" here.',
                           hint="Each statement goes on its own line.")
        self.skip_nl()

    def ident(self, what="a name"):
        t = self.peek()
        if t.kind != "NAME" or t.value in RESERVED:
            found = "the end of the line" if t.kind in ("NEWLINE", "EOF") else f'"{t.value}"'
            extra = f'"{t.value}" is a reserved word.' if t.kind == "NAME" else None
            raise self.err(f"I expected {what} but found {found}.", hint=extra)
        return self.next().value

    # ---- program and blocks -------------------------------------------
    def parse_program(self):
        body = []
        self.skip_nl()
        while self.peek().kind != "EOF":
            body.append(self.statement())
            self.skip_nl()
        return body

    def block(self, stops):
        body = []
        self.skip_nl()
        while True:
            t = self.peek()
            if t.kind == "EOF":
                start = self.open_lines[-1] if self.open_lines else t.line
                raise EchoError(f'The block that starts on line {start} is missing its "end".',
                                start, 'Every when / unless / repeat / while / for / define / blueprint / try needs a matching "end".',
                                incomplete=True)
            if t.kind == "NAME" and t.value in stops:
                return body
            body.append(self.statement())
            self.skip_nl()

    # ---- statements ---------------------------------------------------
    def statement(self):
        t = self.peek()
        if t.kind == "NAME" and (t.value in RESERVED or self.looks_like_command(t)):
            handler = getattr(self, "s_" + t.value, None)
            if handler:
                self.next()
                self.open_lines.append(t.line)
                try:
                    return handler(t)
                finally:
                    self.open_lines.pop()
            if t.value in ("end", "otherwise"):
                raise self.err(f'"{t.value}" does not match any open block.',
                               hint='"end" closes a when/repeat/while/for/define/try block.')
        expr = self.expr()
        node = ("expr", t.line, expr)
        self.end_stmt()
        return node

    def looks_like_command(self, t):
        """'add' and 'remove' are commands, but can still be function names: add(1, 2)"""
        if t.value not in ("add", "remove", "increase", "decrease"):
            return False
        nxt = self.peek(1)
        return nxt.kind not in ("OP", "NEWLINE", "EOF") or (nxt.kind == "OP" and nxt.value in ("[", "{", "-"))

    def s_show(self, t):
        items = [self.expr()]
        while self.is_op(","):
            self.next()
            items.append(self.expr())
        self.end_stmt()
        return ("show", t.line, items)

    def s_let(self, t):
        name = self.ident("a name after \"let\"")
        self.expect_word("be", "after the name")
        value = self.expr()
        self.end_stmt()
        return ("let", t.line, name, value)

    def s_set(self, t):
        target = self.postfix()
        if target[0] not in ("var", "index", "dot"):
            raise self.err('After "set" I need a variable, an item like list[0], or a field like map.name.')
        self.expect_word("to")
        value = self.expr()
        self.end_stmt()
        return ("set", t.line, target, value)

    def s_ask(self, t):
        prompt = self.expr()
        self.expect_word("into", "after the question")
        name = self.ident("a name to store the answer in")
        self.end_stmt()
        return ("ask", t.line, prompt, name)

    def s_add(self, t):
        value = self.expr()
        self.expect_word("to")
        target = self.postfix()
        self.end_stmt()
        return ("add", t.line, value, target)

    def s_remove(self, t):
        value = self.expr()
        self.expect_word("from")
        target = self.postfix()
        self.end_stmt()
        return ("remove", t.line, value, target)

    def s_increase(self, t):
        target = self.postfix()
        if target[0] not in ("var", "index", "dot"):
            raise self.err(f'After "{t.value}" I need a variable, like: {t.value} count by 1')
        amount = ("lit", t.line, 1)
        if self.is_word("by"):
            self.next()
            amount = self.expr()
        self.end_stmt()
        op = "+" if t.value == "increase" else "-"
        return ("set", t.line, target, ("bin", t.line, op, target, amount))

    s_decrease = s_increase

    def s_unless(self, t):
        cond = self.expr()
        self.end_stmt()
        body = self.block({"otherwise", "end"})
        other = None
        if self.is_word("otherwise"):
            self.next(); self.end_stmt()
            other = self.block({"end"})
        self.expect_word("end", 'to close the "unless" block')
        self.end_stmt()
        return ("when", t.line, [(("not", t.line, cond), body)], other)

    def s_blueprint(self, t):
        name = self.ident("a blueprint name")
        params = []
        if self.is_op("("):
            self.next(); self.skip_nl()
            while not self.is_op(")"):
                pname = self.ident("a field name")
                default = None
                if self.is_op(":"):
                    self.next()
                    default = self.expr()
                params.append((pname, default))
                self.skip_nl()
                if self.is_op(","):
                    self.next(); self.skip_nl()
                elif not self.is_op(")"):
                    raise self.err('Fields are separated by commas, and the list ends with ")".')
            self.next()
        self.end_stmt()
        body = self.block({"end"})
        self.next(); self.end_stmt()
        return ("blueprint", t.line, name, params, body)

    def s_when(self, t):
        branches, other = [], None
        cond = self.expr()
        self.end_stmt()
        branches.append((cond, self.block({"otherwise", "end"})))
        while self.is_word("otherwise"):
            self.next()
            if self.is_word("when"):
                self.next()
                cond = self.expr()
                self.end_stmt()
                branches.append((cond, self.block({"otherwise", "end"})))
            else:
                self.end_stmt()
                other = self.block({"end"})
                break
        self.expect_word("end", "to close the \"when\" block")
        self.end_stmt()
        return ("when", t.line, branches, other)

    def s_repeat(self, t):
        if self.is_word("until"):
            self.next()
            cond = self.expr()
            self.end_stmt()
            body = self.block({"end"})
            self.next(); self.end_stmt()
            return ("while", t.line, ("not", t.line, cond), body)
        if self.is_word("forever"):
            self.next(); self.end_stmt()
            body = self.block({"end"})
            self.next(); self.end_stmt()
            return ("while", t.line, ("lit", t.line, True), body)
        count = self.expr()
        self.expect_word("times")
        self.end_stmt()
        body = self.block({"end"})
        self.next(); self.end_stmt()
        return ("repeat", t.line, count, body)

    def s_while(self, t):
        cond = self.expr()
        self.end_stmt()
        body = self.block({"end"})
        self.next(); self.end_stmt()
        return ("while", t.line, cond, body)

    def s_for(self, t):
        self.expect_word("each", 'after "for"')
        names = [self.ident("a loop name")]
        if self.is_op(","):
            self.next()
            names.append(self.ident("a second loop name"))
        if self.is_word("from"):
            if len(names) != 1:
                raise self.err('A counting loop uses one name: for each i from 1 to 10')
            self.next()
            start = self.expr()
            self.expect_word("to")
            stop = self.expr()
            step = None
            if self.is_word("step"):
                self.next()
                step = self.expr()
            self.end_stmt()
            body = self.block({"end"})
            self.next(); self.end_stmt()
            return ("forrange", t.line, names[0], start, stop, step, body)
        self.expect_word("in")
        iterable = self.expr()
        self.end_stmt()
        body = self.block({"end"})
        self.next(); self.end_stmt()
        return ("foreach", t.line, names, iterable, body)

    def s_define(self, t):
        name = self.ident("a function name")
        self.expect_op("(", "after the function name")
        params = []
        self.skip_nl()
        while not self.is_op(")"):
            pname = self.ident("a parameter name")
            default = None
            if self.is_op(":"):          # define greet(name, greeting: "Hello")
                self.next()
                default = self.expr()
            params.append((pname, default))
            self.skip_nl()
            if self.is_op(","):
                self.next(); self.skip_nl()
            elif not self.is_op(")"):
                raise self.err('Parameters are separated by commas, and the list ends with ")".')
        self.next()
        self.end_stmt()
        body = self.block({"end"})
        self.next(); self.end_stmt()
        return ("define", t.line, name, params, body)

    def s_give(self, t):
        value = None
        if self.peek().kind not in ("NEWLINE", "EOF"):
            value = self.expr()
        self.end_stmt()
        return ("give", t.line, value)

    def s_stop(self, t):
        self.end_stmt()
        return ("stop", t.line)

    def s_skip(self, t):
        self.end_stmt()
        return ("skip", t.line)

    def s_try(self, t):
        self.end_stmt()
        body = self.block({"on"})
        self.next()
        self.expect_word("error", 'after "on"')
        var = None
        if self.is_word("as"):
            self.next()
            var = self.ident("a name for the error")
        self.end_stmt()
        handler = self.block({"end"})
        self.next(); self.end_stmt()
        return ("try", t.line, body, var, handler)

    def s_fail(self, t):
        value = self.expr()
        self.end_stmt()
        return ("fail", t.line, value)

    def s_use(self, t):
        path = self.next()
        if path.kind != "STR":
            raise self.err('After "use" put the file name in quotes, like: use "tools.echo"', path)
        alias = None
        if self.is_word("as"):
            self.next()
            alias = self.ident("a module name")
        self.end_stmt()
        return ("use", t.line, path.value, alias)

    # ---- expressions (lowest priority first) -------------------------
    def expr(self):
        return self.or_expr()

    def or_expr(self):
        left = self.and_expr()
        while self.is_word("or"):
            t = self.next()
            left = ("or", t.line, left, self.and_expr())
        return left

    def and_expr(self):
        left = self.not_expr()
        while self.is_word("and"):
            t = self.next()
            left = ("and", t.line, left, self.not_expr())
        return left

    def not_expr(self):
        if self.is_word("not"):
            t = self.next()
            return ("not", t.line, self.not_expr())
        return self.comparison()

    def comparison(self):
        left = self.addition()
        t = self.peek()
        op = None
        if self.is_op("<", ">", "<=", ">=", "==", "!="):
            op = self.next().value
        elif self.is_word("is"):
            self.next()
            if self.is_word("not"):
                self.next(); op = "!="
            elif self.is_word("more") and self.is_word("than", k=1):
                self.next(); self.next(); op = ">"
            elif self.is_word("less") and self.is_word("than", k=1):
                self.next(); self.next(); op = "<"
            elif self.is_word("at") and self.is_word("least", k=1):
                self.next(); self.next(); op = ">="
            elif self.is_word("at") and self.is_word("most", k=1):
                self.next(); self.next(); op = "<="
            else:
                op = "=="
        elif self.is_word("contains"):
            self.next(); op = "contains"
        elif self.is_word("in"):
            self.next(); op = "in"
        if op is None:
            return left
        return ("bin", t.line, op, left, self.addition())

    def addition(self):
        left = self.multiplication()
        while self.is_op("+", "-"):
            t = self.next()
            left = ("bin", t.line, t.value, left, self.multiplication())
        return left

    def multiplication(self):
        left = self.unary()
        while self.is_op("*", "/", "%"):
            t = self.next()
            left = ("bin", t.line, t.value, left, self.unary())
        return left

    def unary(self):
        if self.is_op("-"):
            t = self.next()
            return ("neg", t.line, self.unary())
        return self.power()

    def power(self):
        base = self.postfix()
        if self.is_op("^"):
            t = self.next()
            return ("bin", t.line, "^", base, self.unary())
        return base

    def postfix(self):
        node = self.primary()
        while True:
            if self.is_op("("):
                t = self.next()
                args = self.items(")")
                node = ("call", t.line, node, args)
            elif self.is_op("["):
                t = self.next()
                self.skip_nl()
                idx = self.expr()
                self.skip_nl()
                self.expect_op("]", "to close the index")
                node = ("index", t.line, node, idx)
            elif self.is_op("."):
                t = self.next()
                name = self.peek()
                if name.kind != "NAME":
                    raise self.err('After "." I expected a field name.')
                self.next()
                node = ("dot", t.line, node, name.value)
            else:
                return node

    def items(self, closer):
        out = []
        self.skip_nl()
        while not self.is_op(closer):
            out.append(self.expr())
            self.skip_nl()
            if self.is_op(","):
                self.next(); self.skip_nl()
            elif not self.is_op(closer):
                raise self.err(f'Items are separated by commas, and the list ends with "{closer}".')
        self.next()
        return out

    def primary(self):
        t = self.peek()
        if t.kind == "NUM":
            self.next()
            return ("lit", t.line, t.value)
        if t.kind == "STR":
            self.next()
            return self.string(t)
        if t.kind == "NAME":
            if t.value == "yes":
                self.next(); return ("lit", t.line, True)
            if t.value == "no":
                self.next(); return ("lit", t.line, False)
            if t.value == "nothing":
                self.next(); return ("lit", t.line, None)
            if t.value in RESERVED:
                raise self.err(f'I expected a value but found the word "{t.value}".',
                               hint=f'"{t.value}" is a reserved word, so it can only be used as a command.')
            self.next()
            return ("var", t.line, t.value)
        if t.kind == "OP":
            if t.value == "(":
                self.next()
                self.skip_nl()
                e = self.expr()
                self.skip_nl()
                self.expect_op(")", "to close the bracket")
                return e
            if t.value == "[":
                self.next()
                return ("list", t.line, self.items("]"))
            if t.value == "{":
                self.next()
                return self.map_literal(t)
        found = "the end of the line" if t.kind in ("NEWLINE", "EOF") else f'"{t.value}"'
        raise self.err(f"I expected a value but found {found}.")

    def map_literal(self, t):
        pairs = []
        self.skip_nl()
        while not self.is_op("}"):
            k = self.peek()
            if k.kind == "NAME" and self.is_op(":", k=1) and k.value not in RESERVED:
                self.next()
                key = ("lit", k.line, k.value)       # {name: "Echo"}  ->  key "name"
            else:
                key = self.expr()
            self.expect_op(":", "between a key and its value")
            self.skip_nl()
            pairs.append((key, self.expr()))
            self.skip_nl()
            if self.is_op(","):
                self.next(); self.skip_nl()
            elif not self.is_op("}"):
                raise self.err('Map entries are separated by commas, and the map ends with "}".')
        self.next()
        return ("map", t.line, pairs)

    def string(self, t):
        """Text with {expressions} inside becomes an 'interp' node."""
        raw, parts, buf, i = t.value, [], [], 0
        while i < len(raw):
            c = raw[i]
            if c == "\\" and i + 1 < len(raw):
                buf.append(_ESCAPES.get(raw[i + 1], "\\" + raw[i + 1]))
                i += 2
            elif c == "{":
                depth, j = 1, i + 1
                while j < len(raw) and depth:
                    depth += (raw[j] == "{") - (raw[j] == "}")
                    j += 1
                if depth:
                    raise EchoError('A "{" in this text is never closed. Use \\{ for a literal brace.', t.line)
                if buf:
                    parts.append("".join(buf)); buf = []
                inner = raw[i + 1:j - 1]
                sub = Parser(tokenize(inner, t.line))
                sub.skip_nl()
                node = sub.expr()
                sub.skip_nl()
                if sub.peek().kind != "EOF":
                    raise EchoError(f'I could not read "{{{inner}}}" inside the text.', t.line)
                parts.append(node)
                i = j
            else:
                buf.append(c)
                i += 1
        if not parts:
            return ("lit", t.line, "".join(buf))
        if buf:
            parts.append("".join(buf))
        return ("interp", t.line, parts)


def parse(source):
    return Parser(tokenize(source)).parse_program()
