"""Echo bytecode VM.

The tree-walking interpreter (interpreter.py) reads the syntax tree node by node.
This module does what Python and Java do instead:

  1. COMPILE the tree into a flat list of small instructions (bytecode)
  2. RUN them in one tight loop with a value stack

    set x to 2 + 3        CONST 2 / CONST 3 / BIN + / STORE x
    say x                 LOAD x / SAY 1

See the bytecode of a program with:   echolang bytecode FILE.echo
Run on the old tree-walker with:      echolang run --tree FILE.echo

Rare statements (record, use, global, ask, add, fail, typed set) and a few expressions
(and/or/xor, not, lambdas, slices) are handed to the tree-walker, so both engines give
the same results and the same error messages.
"""
from .errors import EchoError, EchoStopped
from . import interpreter as I

OPS = ("CONST LOAD STORE STORE_TARGET POP SAY BIN CMP JUMP JUMP_IF_NOT LIST MAP INDEX ATTR CALL "
       "TEXT RETURN ITER_EACH ITER_RANGE ITER_TIMES NEXT TRY END_TRY TICK EXPR STMT").split()
for _i, _n in enumerate(OPS):
    globals()[_n] = _i

_NUM = (int, float)


def _div(a, b):                      # same rule as the tree-walker: 6 / 2 is 3, 7 / 2 is 3.5
    if type(a) is int and type(b) is int and a % b == 0:
        return a // b
    return a / b


FAST = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b,
        "%": lambda a, b: a % b, "/": _div}


class Code:
    def __init__(self, name):
        self.name = name
        self.ins = []        # [op, arg, line]
        self.consts = []

    def emit(self, op, arg=None, line=0):
        self.ins.append([op, arg, line])
        return len(self.ins) - 1

    def const(self, v):
        self.consts.append(v)
        return len(self.consts) - 1

    def here(self):
        return len(self.ins)


class Compiler:
    TREE_STATEMENTS = {"Define", "Record", "Use", "Global", "Ask", "Add", "Fail"}
    TREE_EXPRESSIONS = {"Logic", "Not", "Neg", "Lambda", "Slice"}

    def __init__(self, in_function):
        self.in_function = in_function
        self.loops = []          # [continue_target, [break jumps], has_iterator, open tries]
        self.tries = 0           # how many try blocks are open here

    def compile(self, body, name):
        code = Code(name)
        self.block(body, code)
        return code

    def block(self, body, c):
        for st in body:
            self.stmt(st, c)

    # ---- statements ----
    def stmt(self, st, c):
        k, line = st.kind, st.line
        if k in self.TREE_STATEMENTS:
            c.emit(STMT, st, line)
        elif k == "ExprStmt":
            self.expr(st.expr, c)
            c.emit(POP, None, line)
        elif k == "Say":
            for v in st.values:
                self.expr(v, c)
            c.emit(SAY, len(st.values), line)
        elif k == "Set":
            if st.type is not None:
                c.emit(STMT, st, line)
                return
            self.expr(st.value, c)
            if st.target.kind == "Name":
                c.emit(STORE, st.target.name, line)
            else:
                c.emit(STORE_TARGET, st.target, line)
        elif k == "If":
            ends = []
            for i, (cond, body) in enumerate(st.branches):
                self.expr(cond, c)
                jump = c.emit(JUMP_IF_NOT, [None, "if" if i == 0 else "else if"], line)
                self.block(body, c)
                ends.append(c.emit(JUMP, None, line))
                c.ins[jump][1][0] = c.here()
            if st.else_body is not None:
                self.block(st.else_body, c)
            for j in ends:
                c.ins[j][1] = c.here()
        elif k == "While":
            top = c.here()
            self.expr(st.cond, c)
            exit_jump = c.emit(JUMP_IF_NOT, [None, "while"], line)
            c.emit(TICK, None, line)
            self.loop_body(st.body, c, top, False)
            c.emit(JUMP, top, line)
            c.ins[exit_jump][1][0] = c.here()
            self.end_loop(c)
        elif k in ("Repeat", "ForEach", "ForRange"):
            if k == "Repeat":
                self.expr(st.count, c)
                c.emit(ITER_TIMES, None, line)
                names = ()
            elif k == "ForEach":
                self.expr(st.iterable, c)
                c.emit(ITER_EACH, bool(st.var2), line)
                names = (st.var, st.var2) if st.var2 else (st.var,)
            else:
                self.expr(st.start, c)
                self.expr(st.stop, c)
                c.emit(ITER_RANGE, st.step, line)
                names = (st.var,)
            top = c.emit(NEXT, [names, None], line)
            self.loop_body(st.body, c, top, True)
            c.emit(JUMP, top, line)
            c.ins[top][1][1] = c.here()
            self.end_loop(c)
        elif k == "Break":
            if not self.loops:
                c.emit(STMT, st, line)
                return
            self.close_tries(c, line)
            if self.loops[-1][2]:
                c.emit(POP, None, line)            # drop the loop's iterator
            self.loops[-1][1].append(c.emit(JUMP, None, line))
        elif k == "Continue":
            if not self.loops:
                c.emit(STMT, st, line)
                return
            self.close_tries(c, line)
            c.emit(JUMP, self.loops[-1][0], line)
        elif k == "Return":
            if not self.in_function:
                c.emit(STMT, st, line)
                return
            if st.value is None:
                c.emit(CONST, c.const(None), line)
            else:
                self.expr(st.value, c)
            # leaving from inside loops: their iterators are just left on the stack (the frame ends)
            c.emit(RETURN, None, line)
        elif k == "Try":
            setup = c.emit(TRY, [None, st.err], line)
            self.tries += 1
            self.block(st.body, c)
            self.tries -= 1
            c.emit(END_TRY, None, line)
            skip = c.emit(JUMP, None, line)
            c.ins[setup][1][0] = c.here()
            self.block(st.handler, c)
            c.ins[skip][1] = c.here()
        else:
            c.emit(STMT, st, line)

    def close_tries(self, c, line):
        """Leaving a loop from inside try blocks: close the ones opened inside the loop."""
        for _ in range(self.tries - self.loops[-1][3]):
            c.emit(END_TRY, None, line)

    def loop_body(self, body, c, cont, has_iterator):
        self.loops.append([cont, [], has_iterator, self.tries])
        self.block(body, c)

    def end_loop(self, c):
        breaks = self.loops.pop()[1]
        for j in breaks:
            c.ins[j][1] = c.here()

    # ---- expressions ----
    def expr(self, n, c):
        k, line = n.kind, n.line
        if k in ("Num", "Bool"):
            c.emit(CONST, c.const(n.value), line)
        elif k == "Nothing":
            c.emit(CONST, c.const(None), line)
        elif k == "Name":
            c.emit(LOAD, n.name, line)
        elif k == "BinOp":
            self.expr(n.left, c)
            self.expr(n.right, c)
            c.emit(BIN, n.op, line)
        elif k == "Compare":
            self.expr(n.left, c)
            self.expr(n.right, c)
            c.emit(CMP, n.op, line)
        elif k == "Str":
            if all(isinstance(p, str) for p in n.parts):
                c.emit(CONST, c.const("".join(n.parts)), line)
            else:
                for p in n.parts:
                    if isinstance(p, str):
                        c.emit(CONST, c.const(p), line)
                    else:
                        self.expr(p, c)
                c.emit(TEXT, len(n.parts), line)
        elif k == "List":
            for x in n.items:
                self.expr(x, c)
            c.emit(LIST, len(n.items), line)
        elif k == "Map":
            for key, v in n.pairs:
                self.expr(key, c)
                self.expr(v, c)
            c.emit(MAP, len(n.pairs), line)
        elif k == "Index":
            self.expr(n.obj, c)
            self.expr(n.index, c)
            c.emit(INDEX, None, line)
        elif k == "Attr":
            self.expr(n.obj, c)
            c.emit(ATTR, n.name, line)
        elif k == "Call":
            self.expr(n.func, c)
            for a in n.args:
                self.expr(a, c)
            for _, v in n.kwargs:
                self.expr(v, c)
            c.emit(CALL, (len(n.args), tuple(name for name, _ in n.kwargs)), line)
        else:                                   # Logic, Not, Neg, Lambda, Slice
            c.emit(EXPR, n, line)


def _bad_python_error(interp, e, line):
    """Turn a Python error into an Echo error, exactly like Interpreter.execute does."""
    if isinstance(e, RecursionError):
        return interp.error("Too much recursion (a function calls itself too many times).", line, code="E405")
    if isinstance(e, ZeroDivisionError):
        return interp.error("Division by zero.", line, code="E401")
    return interp.error(str(e) or e.__class__.__name__, line, code="E404")


class VM:
    def __init__(self, interp):
        self.interp = interp
        self.cache = {}          # id(body) -> (body, code)

    def code_for(self, body, in_function, name="<program>"):
        hit = self.cache.get(id(body))
        if hit is not None and hit[0] is body:
            return hit[1]
        code = Compiler(in_function).compile(body, name)
        self.cache[id(body)] = (body, code)
        return code

    def run_body(self, body, scope, in_function=True):
        return self.run(self.code_for(body, in_function), scope)

    def run(self, code, scope):
        it = self.interp
        ins, consts = code.ins, code.consts
        builtins, modules, should_stop = it.builtins, it.modules, it.should_stop
        stack, tries = [], []
        push, pop = stack.append, stack.pop
        pc, end = 0, len(ins)
        while pc < end:
            op, arg, line = ins[pc]
            pc += 1
            try:
                if op == LOAD:
                    s = scope
                    while s is not None:
                        if arg in s.vars:
                            push(s.vars[arg])
                            break
                        s = s.parent
                    else:
                        if arg in builtins:
                            push(builtins[arg])
                        elif arg in modules:
                            push(modules[arg])
                        else:
                            push(it.lookup(arg, scope, line))     # raises the friendly E201
                elif op == CONST:
                    push(consts[arg])
                elif op == BIN:
                    b = pop()
                    a = pop()
                    ta, tb = type(a), type(b)
                    if ta in _NUM and tb in _NUM and arg in FAST and (b != 0 or arg in "+-*"):
                        push(FAST[arg](a, b))
                    else:
                        push(it.binop(arg, a, b, line))
                elif op == CMP:
                    b = pop()
                    a = pop()
                    if type(a) in _NUM and type(b) in _NUM:
                        if arg == "<": push(a < b)
                        elif arg == ">": push(a > b)
                        elif arg == "<=": push(a <= b)
                        elif arg == ">=": push(a >= b)
                        elif arg == "==": push(a == b)
                        elif arg == "!=": push(a != b)
                        else: push(it.compare(arg, a, b, line))
                    else:
                        push(it.compare(arg, a, b, line))
                elif op == JUMP_IF_NOT:
                    v = pop()
                    if v is True:
                        pass
                    elif v is False:
                        pc = arg[0]
                    else:
                        raise it.type_error(
                            "The %s condition must be true or false, not %s." % (arg[1], I.describe_value(v)),
                            line, "Compare it, e.g. %s length(items) > 0%s"
                            % (arg[1], "" if arg[1] == "while" else " then"), code="E303")
                elif op == JUMP:
                    pc = arg
                elif op == STORE:
                    if arg in scope.globals_declared or arg in scope.types:
                        it.assign_name(arg, pop(), scope, line)
                    else:
                        scope.vars[arg] = pop()
                elif op == NEXT:
                    try:
                        v = next(stack[-1])
                    except StopIteration:
                        pop()
                        pc = arg[1]
                        continue
                    names = arg[0]
                    if names:
                        if len(names) == 1:
                            pairs = ((names[0], v),)
                        else:
                            pairs = ((names[0], v[0]), (names[1], v[1]))
                        for name, value in pairs:
                            if name in scope.globals_declared or name in scope.types:
                                it.assign_name(name, value, scope, line)
                            else:
                                scope.vars[name] = value
                    it.ticks += 1
                    if should_stop is not None and it.ticks % 200 == 0 and should_stop():
                        raise EchoStopped()
                elif op == CALL:
                    nargs, kwnames = arg
                    if kwnames:
                        kwvals = stack[len(stack) - len(kwnames):]
                        del stack[len(stack) - len(kwnames):]
                        kwargs = dict(zip(kwnames, kwvals))
                    else:
                        kwargs = None
                    if nargs:
                        args = stack[len(stack) - nargs:]
                        del stack[len(stack) - nargs:]
                    else:
                        args = []
                    push(it.call_value(pop(), args, kwargs, line))
                elif op == RETURN:
                    return pop()
                elif op == POP:
                    pop()
                elif op == SAY:
                    vals = stack[len(stack) - arg:] if arg else []
                    del stack[len(stack) - arg:]
                    it.say(*vals)
                elif op == TICK:
                    it.ticks += 1
                    if should_stop is not None and it.ticks % 200 == 0 and should_stop():
                        raise EchoStopped()
                elif op == INDEX:
                    key = pop()
                    push(it.get_index(pop(), key, line))
                elif op == ATTR:
                    push(it.get_attr(pop(), arg, line))
                elif op == TEXT:
                    parts = stack[len(stack) - arg:]
                    del stack[len(stack) - arg:]
                    push("".join(p if type(p) is str else I.show(p) for p in parts))
                elif op == LIST:
                    items = stack[len(stack) - arg:] if arg else []
                    del stack[len(stack) - arg:]
                    push(items)
                elif op == MAP:
                    flat = stack[len(stack) - 2 * arg:] if arg else []
                    del stack[len(stack) - 2 * arg:]
                    push({flat[i]: flat[i + 1] for i in range(0, len(flat), 2)})
                elif op == STORE_TARGET:
                    it.store(arg, pop(), scope, line)
                elif op == ITER_EACH:
                    obj = pop()
                    if isinstance(obj, dict):
                        items = ([(k, v) for k, v in obj.items() if k != "_type"] if arg
                                 else [k for k in obj if k != "_type"])
                    elif isinstance(obj, (list, str, tuple)):
                        items = list(enumerate(obj)) if arg else list(obj)
                    else:
                        raise it.type_error("Can't loop over %s." % I.type_name(obj), line,
                                            "Loop over a list, text or map. For numbers write: for i from 1 to n")
                    push(iter(items))
                elif op == ITER_RANGE:
                    stop = pop()
                    start = pop()
                    push(self.counting(start, stop, arg, scope, line))
                elif op == ITER_TIMES:
                    count = pop()
                    if not I.matches(count, I._INTEGER) or count < 0:
                        raise it.type_error("repeat needs a whole number of times, not %s."
                                            % I.describe_value(count), line)
                    push(iter(range(int(count))))
                elif op == EXPR:
                    push(it.eval(arg, scope))
                elif op == STMT:
                    it.execute(arg, scope)
                elif op == TRY:
                    tries.append((arg[0], len(stack), arg[1]))
                elif op == END_TRY:
                    tries.pop()
                else:
                    raise it.error("Unknown instruction %s." % op, line)
            except (I.BreakSignal, I.ContinueSignal, I.ReturnSignal, EchoStopped):
                raise
            except KeyboardInterrupt:
                raise EchoStopped()
            except Exception as e:
                if not isinstance(e, EchoError):
                    e = _bad_python_error(it, e, line)
                if not tries:
                    raise e
                handler, depth, err_name = tries.pop()
                del stack[depth:]
                if err_name:
                    it.assign_name(err_name, I.error_record(e), scope, line)
                pc = handler
        return None

    def counting(self, start, stop, step_node, scope, line):
        """for i from start to stop [step s] -- the same checks and order as the tree-walker."""
        it = self.interp
        for v, what in ((start, "start"), (stop, "end")):
            if not I._isnum(v):
                raise it.type_error("The loop %s must be a number, not %s." % (what, I.describe_value(v)), line)
        step = it.eval(step_node, scope) if step_node is not None else (1 if stop >= start else -1)
        if not I._isnum(step):
            raise it.type_error("The loop step must be a number.", line)
        if step == 0:
            raise it.error("The loop step can't be 0.", line, code="E404")

        def gen(i=start):
            while (i <= stop) if step > 0 else (i >= stop):
                yield i
                i = i + step
        return gen()


# ---- showing bytecode ---------------------------------------------------
def disassemble(body, out, name="<program>", in_function=False):
    code = Compiler(in_function).compile(body, name)
    functions = []
    out.write("== %s ==\n" % name)
    last = None
    for i, (op, arg, line) in enumerate(code.ins):
        if op == CONST:
            shown = I.show(code.consts[arg], True)
        elif op == NEXT:
            shown = "%s  (when done -> %s)" % (", ".join(arg[0]) or "-", arg[1])
        elif op == JUMP_IF_NOT:
            shown = "-> %s" % arg[0]
        elif op == TRY:
            shown = "on error -> %s" % arg[0]
        elif op == CALL:
            shown = "%d value%s%s" % (arg[0], "" if arg[0] == 1 else "s",
                                      (" + " + ", ".join(arg[1])) if arg[1] else "")
        elif op in (STMT, EXPR):
            shown = "%s  (tree-walker)" % arg.kind
            if arg.kind == "Define":
                shown = "define %s  (its body is shown below)" % arg.name
                functions.append(arg)
        elif op == ITER_EACH:
            shown = "key, value" if arg else ""
        elif op == ITER_EACH:
            shown = "key, value" if arg else ""
        elif op == ITER_RANGE:
            shown = "step given" if arg is not None else ""
        elif op == STORE_TARGET:
            shown = arg.kind.lower()
        elif arg is None:
            shown = ""
        else:
            shown = str(arg)
        ln = "%4d" % line if line != last else "    "
        last = line
        out.write("%s  %4d  %-13s %s\n" % (ln, i, OPS[op], shown))
    for f in functions:
        out.write("\n")
        disassemble(f.body, out, f.name, in_function=True)
