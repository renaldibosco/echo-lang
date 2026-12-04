"""Echo 0.3: blueprints (your own types of things).

    blueprint Primer(name, sequence)
      define tm()
        give melting_temp(me.sequence)
      end
    end
    let p be Primer("Fwd-1", "ATGCGTACGTTAGC")
    show p.name, p.tm()

Fields come from the brackets. Everything made inside the blueprint (let, define)
becomes part of each thing. Inside its functions, "me" is the thing itself.
A function named start() runs automatically when a thing is made.
"""
import sys

from .errors import EchoError
from . import interpreter as I

VERSION = "0.3.0"


class Blueprint:
    def __init__(self, name, params, body, closure):
        self.name, self.params, self.body, self.closure = name, params, body, closure


class Thing(dict):
    """A thing made from a blueprint. It is also a map, so .field and ["field"] work."""
    def __init__(self, blueprint):
        super().__init__()
        self.blueprint = blueprint


def install(interp):
    if getattr(I, "_objects_installed", False):
        return
    I._objects_installed = True
    I.Blueprint, I.Thing = Blueprint, Thing

    old_type_name, old_fmt = I.type_name, I.fmt

    def type_name(v):
        if isinstance(v, Thing): return v.blueprint.name
        if isinstance(v, Blueprint): return "blueprint"
        return old_type_name(v)

    def fmt(v, nested=False):
        if isinstance(v, Thing):
            fields = ", ".join(f"{k}: {fmt(x, True)}" for k, x in v.items()
                               if not isinstance(x, (I.Function, I.Builtin)))
            return f"<{v.blueprint.name} {fields}>" if fields else f"<{v.blueprint.name}>"
        if isinstance(v, Blueprint):
            return f"<blueprint {v.name}>"
        return old_fmt(v, nested)

    I.type_name, I.fmt = type_name, fmt
    for name in ("echo.cli", "echo.stdlib", "echo.biolib"):
        mod = sys.modules.get(name)
        if mod is not None:
            if getattr(mod, "fmt", None) is old_fmt: mod.fmt = fmt
            if getattr(mod, "type_name", None) is old_type_name: mod.type_name = type_name
            if name == "echo.cli": mod.__version__ = VERSION
    sys.modules["echo"].__version__ = VERSION

    def x_blueprint(self, st, env):
        _, line, name, params, body = st
        env.vars[name] = Blueprint(name, params, body, env)

    def make_thing(self, bp, args, line):
        names = [p[0] for p in bp.params]
        required = sum(1 for p in bp.params if p[1] is None)
        if not required <= len(args) <= len(names):
            want = str(required) if required == len(names) else f"{required} to {len(names)}"
            raise EchoError(f"{bp.name} needs {want} value(s) but got {len(args)}.", line,
                            f"It is defined as blueprint {bp.name}({', '.join(names)})")
        thing = Thing(bp)
        inner = I.Env(bp.closure)
        inner.vars["me"] = thing
        for i, (pname, default) in enumerate(bp.params):
            thing[pname] = args[i] if i < len(args) else self.eval(default, bp.closure)
        try:
            self.exec_block(bp.body, inner)
        except I.Return:
            raise EchoError('"give" works inside the functions of a blueprint, not directly in it.', line)
        for k, v in inner.vars.items():
            if k != "me" and k not in thing:
                thing[k] = v
        start = thing.get("start")
        if isinstance(start, I.Function):
            self.call(start, [], line)
        return thing

    old_call = I.Interpreter.call

    def call(self, fn, args, line=None):
        if isinstance(fn, Blueprint):
            return make_thing(self, fn, args, line)
        return old_call(self, fn, args, line)

    I.Interpreter.x_blueprint = x_blueprint
    I.Interpreter.make_thing = make_thing
    I.Interpreter.call = call
