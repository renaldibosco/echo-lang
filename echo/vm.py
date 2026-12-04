"""Echo bytecode VM (stage 3b).

The tree-walking interpreter (interpreter.py) reads the syntax tree directly.
This file does what Python and Java do instead:
  1. COMPILE  the tree into a flat list of tiny instructions (bytecode)
  2. RUN      them in one tight loop with a stack

    let x be 2 + 3          CONST 2 / CONST 3 / BIN + / LET x
    show x                  LOAD x / SHOW 1

See the bytecode of any program with:   ec --bytecode file.echo
Run a program on the VM with:           ec --vm file.echo
"""
from .errors import EchoError
from . import interpreter as I

# ---- opcodes (numbers are fast to compare) ------------------------------
OPS = ("CONST LOAD LET SET POP SHOW BIN NEG NOT JUMP JUMP_IF_FALSE AND_JUMP OR_JUMP "
       "LIST MAP INDEX DOT SET_INDEX SET_DOT CALL RETURN FUNC INTERP ASK ADD REMOVE "
       "ITER RANGE TIMES NEXT TRY END_TRY FAIL TREE").split()
for _i, _n in enumerate(OPS):
    globals()[_n] = _i


class Code:
    def __init__(self, name):
        self.name, self.ins, self.consts = name, [], []

    def emit(self, op, arg=None, line=0):
        self.ins.append([op, arg, line])
        return len(self.ins) - 1

    def const(self, v):
        self.consts.append(v)
        return len(self.consts) - 1


class VMFunction(I.Function):
    """A function whose body is bytecode."""
    def __init__(self, name, params, code, closure):
        super().__init__(name, params, None, closure)
        self.code = code
        self.names = [p[0] for p in params]
        self.required = sum(1 for p in params if p[1] is None)
        self.simple = self.required == len(params)       # no default values


# ---- compiler: tree -> bytecode -----------------------------------------
class Compiler:
    TREE_ONLY = {"use", "blueprint"}      # rare statements are run by the tree-walker

    def __init__(self):
        self.loops = []                   # (continue_target, [break jumps], is_iter)

    def compile(self, program, name="<program>"):
        code = Code(name)
        self.block(program, code)
        return code

    def block(self, body, code):
        for st in body:
            self.stmt(st, code)

    def stmt(self, st, c):
        kind, line = st[0], st[1]
        if kind in self.TREE_ONLY:
            c.emit(TREE, st, line)
        elif kind == "expr":
            self.expr(st[2], c); c.emit(POP, None, line)
        elif kind == "show":
            for e in st[2]: self.expr(e, c)
            c.emit(SHOW, len(st[2]), line)
        elif kind == "let":
            self.expr(st[3], c); c.emit(LET, st[2], line)
        elif kind == "set":
            target = st[2]
            if target[0] == "var":
                self.expr(st[3], c); c.emit(SET, target[2], line)
            elif target[0] == "index":
                self.expr(target[2], c); self.expr(target[3], c); self.expr(st[3], c)
                c.emit(SET_INDEX, None, line)
            else:
                self.expr(target[2], c); self.expr(st[3], c); c.emit(SET_DOT, target[3], line)
        elif kind == "ask":
            self.expr(st[2], c); c.emit(ASK, st[3], line)
        elif kind in ("add", "remove"):
            self.expr(st[2], c); self.expr(st[3], c)
            c.emit(ADD if kind == "add" else REMOVE, None, line)
        elif kind == "when":
            ends = []
            for cond, body in st[2]:
                self.expr(cond, c)
                jf = c.emit(JUMP_IF_FALSE, None, line)
                self.block(body, c)
                ends.append(c.emit(JUMP, None, line))
                c.ins[jf][1] = len(c.ins)
            if st[3] is not None:
                self.block(st[3], c)
            for j in ends: c.ins[j][1] = len(c.ins)
        elif kind == "while":
            top = len(c.ins)
            self.expr(st[2], c)
            jf = c.emit(JUMP_IF_FALSE, None, line)
            self.loop(st[3], c, top, False)
            c.emit(JUMP, top, line)
            c.ins[jf][1] = len(c.ins)
            self.end_loop(c)
        elif kind in ("repeat", "forrange", "foreach"):
            if kind == "repeat":
                self.expr(st[2], c); c.emit(TIMES, None, line); names = ()
            elif kind == "forrange":
                self.expr(st[3], c); self.expr(st[4], c)
                if st[5] is None: c.emit(CONST, c.const(None), line)
                else: self.expr(st[5], c)
                c.emit(RANGE, None, line); names = (st[2],)
            else:
                self.expr(st[3], c); c.emit(ITER, len(st[2]), line); names = tuple(st[2])
            top = c.emit(NEXT, [names, None], line)
            body = st[3] if kind == "repeat" else st[6] if kind == "forrange" else st[4]
            self.loop(body, c, top, True)
            c.emit(JUMP, top, line)
            c.ins[top][1][1] = len(c.ins)
            self.end_loop(c)
        elif kind == "stop":
            if not self.loops:
                raise EchoError('"stop" can only be used inside a loop.', line)
            if self.loops[-1][2]:
                c.emit(POP, None, line)              # drop the loop's iterator
            self.loops[-1][1].append(c.emit(JUMP, None, line))
        elif kind == "skip":
            if not self.loops:
                raise EchoError('"skip" can only be used inside a loop.', line)
            c.emit(JUMP, self.loops[-1][0], line)
        elif kind == "define":
            _, _, name, params, body = st
            sub = Compiler()
            fcode = sub.compile(body, name)
            fcode.emit(CONST, fcode.const(None), line); fcode.emit(RETURN, None, line)
            c.emit(FUNC, (name, params, fcode), line)
        elif kind == "give":
            if st[2] is None: c.emit(CONST, c.const(None), line)
            else: self.expr(st[2], c)
            c.emit(RETURN, None, line)
        elif kind == "try":
            _, _, body, var, handler = st
            setup = c.emit(TRY, [None, var], line)
            self.block(body, c)
            c.emit(END_TRY, None, line)
            jump = c.emit(JUMP, None, line)
            c.ins[setup][1][0] = len(c.ins)
            self.block(handler, c)
            c.ins[jump][1] = len(c.ins)
        elif kind == "fail":
            self.expr(st[2], c); c.emit(FAIL, None, line)
        else:
            c.emit(TREE, st, line)

    def loop(self, body, c, cont, is_iter):
        self.loops.append((cont, [], is_iter))
        self.block(body, c)

    def end_loop(self, c):
        _, breaks, _ = self.loops.pop()
        for j in breaks: c.ins[j][1] = len(c.ins)

    def expr(self, n, c):
        kind, line = n[0], n[1]
        if kind == "lit":
            c.emit(CONST, c.const(n[2]), line)
        elif kind == "var":
            c.emit(LOAD, n[2], line)
        elif kind == "bin":
            self.expr(n[3], c); self.expr(n[4], c); c.emit(BIN, n[2], line)
        elif kind == "neg":
            self.expr(n[2], c); c.emit(NEG, None, line)
        elif kind == "not":
            self.expr(n[2], c); c.emit(NOT, None, line)
        elif kind in ("and", "or"):
            self.expr(n[2], c)
            j = c.emit(AND_JUMP if kind == "and" else OR_JUMP, None, line)
            self.expr(n[3], c)
            c.ins[j][1] = len(c.ins)
        elif kind == "list":
            for x in n[2]: self.expr(x, c)
            c.emit(LIST, len(n[2]), line)
        elif kind == "map":
            for k, v in n[2]: self.expr(k, c); self.expr(v, c)
            c.emit(MAP, len(n[2]), line)
        elif kind == "index":
            self.expr(n[2], c); self.expr(n[3], c); c.emit(INDEX, None, line)
        elif kind == "dot":
            self.expr(n[2], c); c.emit(DOT, n[3], line)
        elif kind == "call":
            self.expr(n[2], c)
            for a in n[3]: self.expr(a, c)
            c.emit(CALL, len(n[3]), line)
        elif kind == "interp":
            for p in n[2]:
                if isinstance(p, str): c.emit(CONST, c.const(p), line)
                else: self.expr(p, c)
            c.emit(INTERP, len(n[2]), line)
        else:
            raise EchoError(f"The VM cannot compile {kind} yet.", line)


# ---- the virtual machine ------------------------------------------------
def _times(n, line):
    if not I.is_num(n) or n != int(n) or n < 0:
        raise EchoError(f'"repeat" needs a whole number of times, not {I.fmt(n, True)}.', line)
    return iter(range(int(n)))


def _range(start, stop, step, line):
    if step is None:
        step = (1 if start <= stop else -1) if I.is_num(start) and I.is_num(stop) else 1
    for v in (start, stop, step):
        if not I.is_num(v):
            raise EchoError(f"A counting loop needs numbers, not {I.fmt(v, True)}.", line)
    if step == 0:
        raise EchoError("The step of a counting loop cannot be 0.", line)
    def gen(i=start):
        while (i <= stop) if step > 0 else (i >= stop):
            yield I.norm_num(i)
            i += step
    return gen()


def _norm(v):
    return int(v) if type(v) is float and v.is_integer() and abs(v) < 1e15 else v


def _div(a, b):
    if b == 0:
        raise EchoError("I cannot divide by zero.")
    return _norm(a / b)


def _mod(a, b):
    if b == 0:
        raise EchoError("I cannot divide by zero.")
    return _norm(a % b)


FAST = {      # number-with-number operations, done directly (the common case)
    "+": lambda a, b: _norm(a + b), "-": lambda a, b: _norm(a - b), "*": lambda a, b: _norm(a * b),
    "/": _div, "%": _mod,
    "<": lambda a, b: a < b, ">": lambda a, b: a > b, "<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b,
    "==": lambda a, b: a == b, "!=": lambda a, b: a != b,
}


class VM:
    def __init__(self, interp):
        self.interp = interp
        old_call = I.Interpreter.call
        vm = self
        def call(it, fn, args, line=None):        # let built-ins like map() call VM functions
            if isinstance(fn, VMFunction):
                return vm.call_function(fn, args, line)
            return old_call(it, fn, args, line)
        interp.call = call.__get__(interp)

    def call_function(self, fn, args, line):
        it = self.interp
        names, required = fn.names, fn.required
        if fn.simple and len(args) == required and it.depth < I.MAX_CALL_DEPTH:
            local = I.Env(fn.closure)
            local.vars = dict(zip(names, args))
            it.depth += 1
            try:
                return self.run(fn.code, local)
            finally:
                it.depth -= 1
        if not required <= len(args) <= len(names):
            want = str(required) if required == len(names) else f"{required} to {len(names)}"
            raise EchoError(f"{fn.name} needs {want} value(s) but got {len(args)}.", line,
                            f"It is defined as {fn.name}({', '.join(names)})")
        if it.depth >= I.MAX_CALL_DEPTH:
            raise EchoError("Too many nested function calls.", line,
                            "Is a function calling itself without ever stopping?")
        local = I.Env(fn.closure)
        for i, (pname, default) in enumerate(fn.params):
            local.vars[pname] = args[i] if i < len(args) else it.eval(default, fn.closure)
        it.depth += 1
        try:
            return self.run(fn.code, local)
        finally:
            it.depth -= 1

    def run(self, code, env):
        it, fmt, truthy = self.interp, I.fmt, I.truthy
        builtins = it.builtins
        ins, consts = code.ins, code.consts
        stack, tries = [], []
        push, pop = stack.append, stack.pop
        pc, n = 0, len(ins)
        while pc < n:
            op, arg, line = ins[pc]
            pc += 1
            try:
                if op == LOAD:
                    e = env
                    while e is not None:
                        v = e.vars
                        if arg in v:
                            push(v[arg]); break
                        e = e.parent
                    else:
                        it.e_var(("var", line, arg), env)       # raises the friendly error
                elif op == CONST:
                    push(consts[arg])
                elif op == BIN:
                    b = pop(); a = pop()
                    ta, tb = type(a), type(b)
                    if (ta is int or ta is float) and (tb is int or tb is float) and arg in FAST:
                        push(FAST[arg](a, b))
                    else:
                        push(it.e_bin(("bin", line, arg, ("lit", line, a), ("lit", line, b)), env))
                elif op == JUMP_IF_FALSE:
                    if not truthy(pop()): pc = arg
                elif op == JUMP:
                    pc = arg
                elif op == LET:
                    env.vars[arg] = pop()
                elif op == SET:
                    e = env
                    while e is not None and arg not in e.vars:
                        e = e.parent
                    if e is None or e is builtins:
                        it.x_set(("set", line, ("var", line, arg), ("lit", line, pop())), env)
                    else:
                        e.vars[arg] = pop()
                elif op == POP:
                    pop()
                elif op == CALL:
                    args = stack[-arg:] if arg else []
                    del stack[len(stack) - arg:]
                    fn = pop()
                    if isinstance(fn, VMFunction):
                        push(self.call_function(fn, args, line))
                    else:
                        push(it.call(fn, args, line))
                elif op == RETURN:
                    return pop()
                elif op == NEXT:
                    try:
                        v = next(stack[-1])
                    except StopIteration:
                        pop(); pc = arg[1]; continue
                    names = arg[0]
                    if len(names) == 1:
                        env.vars[names[0]] = v
                    elif len(names) == 2:
                        env.vars[names[0]], env.vars[names[1]] = v
                elif op == SHOW:
                    vals = stack[-arg:]; del stack[len(stack) - arg:]
                    it.out.write(" ".join(fmt(v) for v in vals) + "\n")
                elif op == INDEX:
                    i = pop(); o = pop()
                    push(it.e_index(("index", line, ("lit", line, o), ("lit", line, i)), env))
                elif op == DOT:
                    push(it.e_dot(("dot", line, ("lit", line, pop()), arg), env))
                elif op == AND_JUMP:
                    if truthy(stack[-1]): pop()
                    else: pc = arg
                elif op == OR_JUMP:
                    if truthy(stack[-1]): pc = arg
                    else: pop()
                elif op == NOT:
                    push(not truthy(pop()))
                elif op == NEG:
                    push(it.e_neg(("neg", line, ("lit", line, pop())), env))
                elif op == LIST:
                    vals = stack[-arg:] if arg else []
                    del stack[len(stack) - arg:]
                    push(vals)
                elif op == MAP:
                    flat = stack[-2 * arg:] if arg else []
                    del stack[len(stack) - 2 * arg:]
                    m = {}
                    for k in range(0, len(flat), 2):
                        it.check_key(flat[k], line); m[flat[k]] = flat[k + 1]
                    push(m)
                elif op == INTERP:
                    vals = stack[-arg:]; del stack[len(stack) - arg:]
                    push("".join(v if type(v) is str else fmt(v) for v in vals))
                elif op == SET_INDEX:
                    v = pop(); i = pop(); o = pop()
                    it.x_set(("set", line, ("index", line, ("lit", line, o), ("lit", line, i)), ("lit", line, v)), env)
                elif op == SET_DOT:
                    v = pop(); o = pop()
                    it.x_set(("set", line, ("dot", line, ("lit", line, o), arg), ("lit", line, v)), env)
                elif op in (ITER, RANGE, TIMES):
                    if op == TIMES:
                        push(_times(pop(), line))
                    elif op == RANGE:
                        step = pop(); stop = pop(); start = pop()
                        push(_range(start, stop, step, line))
                    else:
                        seq = pop()
                        if isinstance(seq, (str, list)):
                            items = list(seq)
                            push(iter(items) if arg == 1 else iter(enumerate(items)))
                        elif isinstance(seq, dict):
                            push(iter(list(seq)) if arg == 1 else iter(list(seq.items())))
                        else:
                            raise EchoError(f"I cannot loop over a {I.type_name(seq)}.", line,
                                            "Loop over a list, text or map, or count with: for each i from 1 to 10")
                elif op == FUNC:
                    name, params, fcode = arg
                    env.vars[name] = VMFunction(name, params, fcode, env)
                elif op == ASK:
                    it.x_ask(("ask", line, ("lit", line, pop()), arg), env)
                elif op in (ADD, REMOVE):
                    t = pop(); v = pop()
                    it.exec(("add" if op == ADD else "remove", line, ("lit", line, v), ("lit", line, t)), env)
                elif op == TRY:
                    tries.append((arg[0], len(stack), arg[1]))
                elif op == END_TRY:
                    tries.pop()
                elif op == FAIL:
                    raise EchoError(fmt(pop()), line)
                elif op == TREE:
                    it.exec(arg, env)
                else:
                    raise EchoError(f"Unknown instruction {op}.", line)
            except EchoError as e:
                if e.line is None: e.line = line
                if not tries:
                    raise
                handler, depth, var = tries.pop()
                del stack[depth:]
                if var: env.vars[var] = e.message
                pc = handler
        return None


# ---- tools for the command line -----------------------------------------
def disassemble(code, out, indent=""):
    out.write(f"{indent}== {code.name} ==\n")
    subs = []
    last = None
    for i, (op, arg, line) in enumerate(code.ins):
        name = OPS[op]
        if op == CONST: shown = I.fmt(code.consts[arg], True)
        elif op == FUNC: shown = f"{arg[0]}({', '.join(p[0] for p in arg[1])})"; subs.append(arg[2])
        elif op == NEXT: shown = f"{', '.join(arg[0]) or '-'}  else -> {arg[1]}"
        elif op == TRY: shown = f"on error -> {arg[0]}"
        elif op == TREE: shown = f"({arg[0]} statement, run by the tree-walker)"
        elif arg is None: shown = ""
        else: shown = str(arg)
        ln = f"{line:>4}" if line != last else "    "
        last = line
        out.write(f"{indent}{ln}  {i:>4}  {name:<14}{shown}\n")
    for s in subs:
        out.write("\n")
        disassemble(s, out, indent)


def run_program(program, interp):
    code = Compiler().compile(program)
    VM(interp).run(code, interp.globals)


def enable():
    """Make programs run on the VM. The REPL and modules (use) keep the tree-walker."""
    if getattr(I.Interpreter, "_vm_enabled", False):
        return
    old_run = I.Interpreter.run
    def run(self, program, env=None, echo_values=False):
        if env is None and not echo_values:
            return run_program(program, self)
        return old_run(self, program, env, echo_values)
    I.Interpreter.run = run
    I.Interpreter._vm_enabled = True
