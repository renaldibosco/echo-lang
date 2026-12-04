"""Stage 3: walk the tree and make things happen."""
import difflib
import math
import os
import sys

from .errors import EchoError
from .parser import parse

MAX_CALL_DEPTH = 1500


# ---- values -------------------------------------------------------------
class Function:
    def __init__(self, name, params, body, closure):
        self.name, self.params, self.body, self.closure = name, params, body, closure


class Builtin:
    def __init__(self, name, fn, min_args=0, max_args=None):
        self.name, self.fn, self.min_args, self.max_args = name, fn, min_args, max_args


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def type_name(v):
    if v is None: return "nothing"
    if isinstance(v, bool): return "yes/no"
    if is_num(v): return "number"
    if isinstance(v, str): return "text"
    if isinstance(v, list): return "list"
    if isinstance(v, dict): return "map"
    if isinstance(v, (Function, Builtin)): return "function"
    return type(v).__name__


def fmt(v, nested=False):
    """How a value looks when shown."""
    if v is None: return "nothing"
    if v is True: return "yes"
    if v is False: return "no"
    if isinstance(v, float):
        if math.isinf(v) or math.isnan(v): return str(v)
        return str(int(v)) if v.is_integer() else repr(round(v, 10))
    if isinstance(v, str): return f'"{v}"' if nested else v
    if isinstance(v, list): return "[" + ", ".join(fmt(x, True) for x in v) + "]"
    if isinstance(v, dict): return "{" + ", ".join(f"{fmt(k, True)}: {fmt(x, True)}" for k, x in v.items()) + "}"
    if isinstance(v, Function): return f"<function {v.name}>"
    if isinstance(v, Builtin): return f"<built-in {v.name}>"
    return str(v)


def norm_num(v):
    return int(v) if isinstance(v, float) and v.is_integer() and abs(v) < 1e15 else v


def equal(a, b):
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    return a == b


def truthy(v):
    if v is None or v is False: return False
    if is_num(v): return v != 0
    if isinstance(v, (str, list, dict)): return len(v) > 0
    return True


# ---- environments -------------------------------------------------------
class Env:
    def __init__(self, parent=None):
        self.vars, self.parent = {}, parent

    def find(self, name):
        e = self
        while e:
            if name in e.vars:
                return e
            e = e.parent
        return None

    def all_names(self):
        names, e = set(), self
        while e:
            names |= set(e.vars)
            e = e.parent
        return names


class Return(Exception):
    def __init__(self, value): self.value = value
class Stop(Exception): pass
class Skip(Exception): pass


# ---- the interpreter ----------------------------------------------------
class Interpreter:
    def __init__(self, out=None, input_fn=None, base_dir=None):
        from . import stdlib, biolib
        self.out = out or sys.stdout
        self.input_fn = input_fn or input
        self.base_dir = base_dir or os.getcwd()
        self.depth = 0
        self.modules = {}
        self.builtins = Env()
        stdlib.install(self)
        biolib.install(self)          # Echo Bio: DNA, RNA, proteins, genomes
        self.globals = Env(self.builtins)

    # -- running --
    def run(self, program, env=None, echo_values=False):
        env = env or self.globals
        for st in program:
            if echo_values and st[0] == "expr":
                v = self.eval(st[2], env)
                if v is not None:
                    self.out.write(fmt(v, True) + "\n")
            else:
                self.exec(st, env)

    def run_source(self, source, env=None):
        self.run(parse(source), env)

    def exec_block(self, body, env):
        for st in body:
            self.exec(st, env)

    def exec(self, st, env):
        getattr(self, "x_" + st[0])(st, env)

    def eval(self, node, env):
        return getattr(self, "e_" + node[0])(node, env)

    # -- statements --
    def x_expr(self, st, env): self.eval(st[2], env)

    def x_show(self, st, env):
        self.out.write(" ".join(fmt(self.eval(e, env)) for e in st[2]) + "\n")

    def x_let(self, st, env):
        env.vars[st[2]] = self.eval(st[3], env)

    def x_set(self, st, env):
        _, line, target, vexpr = st
        value = self.eval(vexpr, env)
        kind = target[0]
        if kind == "var":
            owner = env.find(target[2])
            if owner is None:
                raise EchoError(f'"{target[2]}" does not exist yet.', line,
                                f'Create it first with: let {target[2]} be ...')
            if owner is self.builtins:
                raise EchoError(f'"{target[2]}" is built in and cannot be changed.', line,
                                f"Use a different name, or: let {target[2]} be ...")
            owner.vars[target[2]] = value
        elif kind == "index":
            obj, idx = self.eval(target[2], env), self.eval(target[3], env)
            if isinstance(obj, list):
                self.check_index(obj, idx, line)
                obj[idx] = value
            elif isinstance(obj, dict):
                self.check_key(idx, line)
                obj[idx] = value
            else:
                raise EchoError(f"I can only set items inside a list or a map, not a {type_name(obj)}.", line)
        else:
            obj = self.eval(target[2], env)
            if not isinstance(obj, dict):
                raise EchoError(f"Only a map has fields, not a {type_name(obj)}.", line)
            obj[target[3]] = value

    def x_ask(self, st, env):
        prompt = fmt(self.eval(st[2], env))
        try:
            answer = self.input_fn(prompt)
        except EOFError:
            answer = ""
        owner = env.find(st[3])
        if owner is None or owner is self.builtins:
            owner = env
        owner.vars[st[3]] = answer

    def x_add(self, st, env):
        value, target = self.eval(st[2], env), self.eval(st[3], env)
        if not isinstance(target, list):
            raise EchoError(f'"add ... to" needs a list, but this is a {type_name(target)}.', st[1])
        target.append(value)

    def x_remove(self, st, env):
        value, target = self.eval(st[2], env), self.eval(st[3], env)
        if isinstance(target, list):
            for i, item in enumerate(target):
                if equal(item, value):
                    del target[i]
                    return
            raise EchoError(f"{fmt(value, True)} is not in that list.", st[1])
        if isinstance(target, dict):
            if value not in target:
                raise EchoError(f"{fmt(value, True)} is not a key in that map.", st[1])
            del target[value]
            return
        raise EchoError(f'"remove ... from" needs a list or map, but this is a {type_name(target)}.', st[1])

    def x_when(self, st, env):
        for cond, body in st[2]:
            if truthy(self.eval(cond, env)):
                self.exec_block(body, env)
                return
        if st[3] is not None:
            self.exec_block(st[3], env)

    def x_repeat(self, st, env):
        n = self.eval(st[2], env)
        if not is_num(n) or n != int(n) or n < 0:
            raise EchoError(f"\"repeat\" needs a whole number of times, not {fmt(n, True)}.", st[1])
        for _ in range(int(n)):
            try:
                self.exec_block(st[3], env)
            except Skip:
                continue
            except Stop:
                break

    def x_while(self, st, env):
        while truthy(self.eval(st[2], env)):
            try:
                self.exec_block(st[3], env)
            except Skip:
                continue
            except Stop:
                break

    def x_foreach(self, st, env):
        _, line, names, iterable, body = st
        seq = self.eval(iterable, env)
        if isinstance(seq, str):
            items = list(seq)
        elif isinstance(seq, list):
            items = list(seq)
        elif isinstance(seq, dict):
            items = list(seq.items())
        else:
            raise EchoError(f"I cannot loop over a {type_name(seq)}.", line,
                            "Loop over a list, text or map, or count with: for each i from 1 to 10")
        for n, item in enumerate(items):
            if len(names) == 1:
                env.vars[names[0]] = item if not isinstance(seq, dict) else item[0]
            elif isinstance(seq, dict):
                env.vars[names[0]], env.vars[names[1]] = item
            else:
                env.vars[names[0]], env.vars[names[1]] = n, item
            try:
                self.exec_block(body, env)
            except Skip:
                continue
            except Stop:
                break

    def x_forrange(self, st, env):
        _, line, name, a, b, c, body = st
        start, stop = self.eval(a, env), self.eval(b, env)
        step = self.eval(c, env) if c else (1 if start <= stop else -1) if is_num(start) and is_num(stop) else 1
        for v in (start, stop, step):
            if not is_num(v):
                raise EchoError(f"A counting loop needs numbers, not {fmt(v, True)}.", line)
        if step == 0:
            raise EchoError("The step of a counting loop cannot be 0.", line)
        i = start
        while (i <= stop) if step > 0 else (i >= stop):
            env.vars[name] = norm_num(i)
            try:
                self.exec_block(body, env)
            except Skip:
                pass
            except Stop:
                break
            i += step

    def x_define(self, st, env):
        _, line, name, params, body = st
        env.vars[name] = Function(name, params, body, env)

    def x_give(self, st, env):
        raise Return(self.eval(st[2], env) if st[2] is not None else None)

    def x_stop(self, st, env): raise Stop()
    def x_skip(self, st, env): raise Skip()

    def x_try(self, st, env):
        _, line, body, var, handler = st
        try:
            self.exec_block(body, env)
        except EchoError as e:
            if var:
                env.vars[var] = e.message
            self.exec_block(handler, env)

    def x_fail(self, st, env):
        raise EchoError(fmt(self.eval(st[2], env)), st[1])

    def x_use(self, st, env):
        _, line, path, alias = st
        full = path if os.path.isabs(path) else os.path.join(self.base_dir, path)
        if not os.path.exists(full):
            raise EchoError(f'I could not find the file "{path}".', line, f"I looked in {self.base_dir}")
        full = os.path.abspath(full)
        if full not in self.modules:
            with open(full, encoding="utf-8-sig") as f:
                source = f.read()
            module_env = Env(self.builtins)
            self.modules[full] = {}
            saved = self.base_dir
            self.base_dir = os.path.dirname(full)
            try:
                self.run(parse(source), module_env)
            except EchoError as e:
                raise EchoError(f'Inside "{path}": {e.message}', line, e.hint)
            finally:
                self.base_dir = saved
            self.modules[full] = dict(module_env.vars)
        name = alias or os.path.splitext(os.path.basename(path))[0]
        env.vars[name] = self.modules[full]

    # -- expressions --
    def e_lit(self, n, env): return n[2]

    def e_interp(self, n, env):
        return "".join(p if isinstance(p, str) else fmt(self.eval(p, env)) for p in n[2])

    def e_var(self, n, env):
        owner = env.find(n[2])
        if owner is None:
            close = difflib.get_close_matches(n[2], env.all_names(), n=1, cutoff=0.6)
            hint = f'Did you mean "{close[0]}"?' if close else f'Create it first with: let {n[2]} be ...'
            raise EchoError(f'I do not know "{n[2]}".', n[1], hint)
        return owner.vars[n[2]]

    def e_list(self, n, env): return [self.eval(x, env) for x in n[2]]

    def e_map(self, n, env):
        out = {}
        for k, v in n[2]:
            key = self.eval(k, env)
            self.check_key(key, n[1])
            out[key] = self.eval(v, env)
        return out

    def e_neg(self, n, env):
        v = self.eval(n[2], env)
        if not is_num(v):
            raise EchoError(f"I cannot make a {type_name(v)} negative.", n[1])
        return -v

    def e_not(self, n, env): return not truthy(self.eval(n[2], env))

    def e_and(self, n, env):
        l = self.eval(n[2], env)
        return self.eval(n[3], env) if truthy(l) else l

    def e_or(self, n, env):
        l = self.eval(n[2], env)
        return l if truthy(l) else self.eval(n[3], env)

    def e_index(self, n, env):
        obj, idx = self.eval(n[2], env), self.eval(n[3], env)
        if isinstance(obj, (list, str)):
            self.check_index(obj, idx, n[1])
            return obj[idx]
        if isinstance(obj, dict):
            if idx not in obj:
                raise EchoError(f"This map has no key {fmt(idx, True)}.", n[1],
                                f"Its keys are: {', '.join(fmt(k, True) for k in obj)}" if obj else "The map is empty.")
            return obj[idx]
        raise EchoError(f"I cannot look inside a {type_name(obj)} with [ ].", n[1])

    def e_dot(self, n, env):
        obj = self.eval(n[2], env)
        if not isinstance(obj, dict):
            raise EchoError(f'A {type_name(obj)} has no field "{n[3]}".', n[1], "Only maps (and modules) have fields.")
        if n[3] not in obj:
            raise EchoError(f'There is no field "{n[3]}" here.', n[1],
                            f"Available: {', '.join(map(str, obj))}" if obj else None)
        return obj[n[3]]

    def e_call(self, n, env):
        fn = self.eval(n[2], env)
        args = [self.eval(a, env) for a in n[3]]
        return self.call(fn, args, n[1])

    def e_bin(self, n, env):
        _, line, op, l, r = n
        a, b = self.eval(l, env), self.eval(r, env)
        if op == "==": return equal(a, b)
        if op == "!=": return not equal(a, b)
        if op == "contains": return self.contains(a, b, line)
        if op == "in": return self.contains(b, a, line)
        if op in ("<", ">", "<=", ">="):
            if (is_num(a) and is_num(b)) or (isinstance(a, str) and isinstance(b, str)):
                return {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]
            raise EchoError(f"I cannot compare a {type_name(a)} with a {type_name(b)}.", line,
                            "Compare number with number, or text with text.")
        return self.arith(op, a, b, line)

    # -- helpers --
    def arith(self, op, a, b, line):
        if op == "+":
            if is_num(a) and is_num(b): return norm_num(a + b)
            if isinstance(a, str) or isinstance(b, str): return fmt(a) + fmt(b)
            if isinstance(a, list) and isinstance(b, list): return a + b
        elif op == "*":
            if is_num(a) and is_num(b): return norm_num(a * b)
            if isinstance(a, (str, list)) and is_num(b) and b == int(b): return a * int(max(b, 0))
            if is_num(a) and isinstance(b, (str, list)) and a == int(a): return b * int(max(a, 0))
        elif is_num(a) and is_num(b):
            try:
                if op == "-": return norm_num(a - b)
                if op == "/": return norm_num(a / b)
                if op == "%": return norm_num(a % b)
                if op == "^": return norm_num(a ** b)
            except ZeroDivisionError:
                raise EchoError("I cannot divide by zero.", line)
            except OverflowError:
                raise EchoError("That number is too big for me.", line)
        raise EchoError(f"I cannot do {type_name(a)} {op} {type_name(b)}.", line,
                        'To join text and numbers use: "Total: " + text(5), or write "Total: {5}".'
                        if op == "+" else None)

    def contains(self, container, item, line):
        if isinstance(container, str):
            if not isinstance(item, str):
                raise EchoError("Text can only contain other text.", line)
            return item in container
        if isinstance(container, list):
            return any(equal(x, item) for x in container)
        if isinstance(container, dict):
            return item in container
        raise EchoError(f"A {type_name(container)} cannot contain things.", line)

    def check_index(self, seq, idx, line):
        if not is_num(idx) or idx != int(idx):
            raise EchoError(f"A position must be a whole number, not {fmt(idx, True)}.", line)
        if not -len(seq) <= idx < len(seq):
            raise EchoError(f"Position {int(idx)} does not exist; this has {len(seq)} item(s) "
                            f"(positions 0 to {len(seq) - 1}).", line,
                            "The first item is at position 0, the last is at -1.")

    def check_key(self, key, line):
        if isinstance(key, bool) or not isinstance(key, (str, int, float)):
            raise EchoError(f"A map key must be text or a number, not {type_name(key)}.", line)

    def call(self, fn, args, line=None):
        if isinstance(fn, Builtin):
            if len(args) < fn.min_args or (fn.max_args is not None and len(args) > fn.max_args):
                want = (str(fn.min_args) if fn.min_args == fn.max_args
                        else f"{fn.min_args} to {fn.max_args}" if fn.max_args is not None
                        else f"at least {fn.min_args}")
                raise EchoError(f"{fn.name} needs {want} value(s) but got {len(args)}.", line)
            try:
                return fn.fn(*args)
            except EchoError as e:
                if e.line is None: e.line = line
                raise
            except (TypeError, ValueError, OSError, KeyError, IndexError, OverflowError) as e:
                raise EchoError(f"{fn.name}: {e}", line)
        if isinstance(fn, Function):
            names = [p[0] for p in fn.params]
            required = sum(1 for p in fn.params if p[1] is None)
            if not required <= len(args) <= len(names):
                want = str(required) if required == len(names) else f"{required} to {len(names)}"
                raise EchoError(f"{fn.name} needs {want} value(s) but got {len(args)}.", line,
                                f"It is defined as {fn.name}({', '.join(names)})")
            if self.depth >= MAX_CALL_DEPTH:
                raise EchoError("Too many nested function calls.", line,
                                "Is a function calling itself without ever stopping?")
            local = Env(fn.closure)
            for i, (pname, default) in enumerate(fn.params):
                local.vars[pname] = args[i] if i < len(args) else self.eval(default, fn.closure)
            self.depth += 1
            try:
                self.exec_block(fn.body, local)
            except Return as r:
                return r.value
            except (Stop, Skip):
                raise EchoError('"stop"/"skip" can only be used inside a loop.', line)
            finally:
                self.depth -= 1
            return None
        raise EchoError(f"I cannot call a {type_name(fn)} like a function.", line,
                        "Only functions can be followed by ( ).")
