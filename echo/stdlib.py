"""The built-in functions every Echo program can use."""
import base64
import hashlib
import hmac
import json
import math
import os
import random
import re
import secrets
import socket
import time
from datetime import datetime

from .errors import EchoError
from .interpreter import Builtin, Function, fmt, is_num, type_name, equal, norm_num, truthy

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def install(interp):
    from . import objects          # Echo 0.3: blueprints
    objects.install(interp)
    env = interp.builtins

    def reg(name, min_args=0, max_args=None):
        def deco(fn):
            env.vars[name] = Builtin(name, fn, min_args, max_args if max_args is not None else min_args)
            return fn
        return deco

    def reg_many(name, min_args):
        def deco(fn):
            env.vars[name] = Builtin(name, fn, min_args, None)
            return fn
        return deco

    def need(v, kind, fname):
        ok = {"number": is_num, "text": lambda x: isinstance(x, str),
              "list": lambda x: isinstance(x, list), "map": lambda x: isinstance(x, dict)}[kind](v)
        if not ok:
            raise EchoError(f"{fname} needs a {kind}, but got a {type_name(v)}.")
        return v

    # ---- basics -----------------------------------------------------------
    @reg("text", 1)
    def _text(x): return fmt(x)

    @reg("number", 1)
    def _number(x):
        if is_num(x): return x
        if isinstance(x, bool): return 1 if x else 0
        if isinstance(x, str):
            s = x.strip()
            try:
                return int(s)
            except ValueError:
                try:
                    return norm_num(float(s))
                except ValueError:
                    pass
        raise EchoError(f"I cannot turn {fmt(x, True)} into a number.")

    @reg("type", 1)
    def _type(x): return type_name(x)

    @reg("length", 1)
    def _length(x):
        if isinstance(x, (str, list, dict)): return len(x)
        raise EchoError(f"A {type_name(x)} has no length.")

    @reg("expect", 1, 2)
    def _expect(cond, message="Expectation failed"):
        if not truthy(cond): raise EchoError(fmt(message))

    @reg("exit", 0, 1)
    def _exit(code=0): raise SystemExit(code)

    # ---- math -------------------------------------------------------------
    @reg("round", 1, 2)
    def _round(x, digits=0):
        need(x, "number", "round")
        r = round(x, int(digits))
        return int(r) if digits == 0 else r

    @reg("floor", 1)
    def _floor(x): return math.floor(need(x, "number", "floor"))

    @reg("ceil", 1)
    def _ceil(x): return math.ceil(need(x, "number", "ceil"))

    @reg("sqrt", 1)
    def _sqrt(x):
        if need(x, "number", "sqrt") < 0: raise EchoError("I cannot take the square root of a negative number.")
        return norm_num(math.sqrt(x))

    @reg("abs", 1)
    def _abs(x): return abs(need(x, "number", "abs"))

    def _nums(args, fname):
        vals = args[0] if len(args) == 1 and isinstance(args[0], list) else list(args)
        if not vals: raise EchoError(f"{fname} needs at least one number.")
        for v in vals:
            if not is_num(v): raise EchoError(f"{fname} works on numbers, but got a {type_name(v)}.")
        return vals

    @reg_many("min", 1)
    def _min(*a): return min(_nums(a, "min"))

    @reg_many("max", 1)
    def _max(*a): return max(_nums(a, "max"))

    @reg_many("sum", 1)
    def _sum(*a): return norm_num(sum(_nums(a, "sum"))) if (a[0] != [] or len(a) > 1) else 0

    @reg("random", 2)
    def _random(a, b):
        need(a, "number", "random"); need(b, "number", "random")
        return random.randint(int(a), int(b))

    # ---- text -------------------------------------------------------------
    @reg("upper", 1)
    def _upper(t): return need(t, "text", "upper").upper()

    @reg("lower", 1)
    def _lower(t): return need(t, "text", "lower").lower()

    @reg("title", 1)
    def _title(t): return need(t, "text", "title").title()

    @reg("trim", 1)
    def _trim(t): return need(t, "text", "trim").strip()

    @reg("split", 1, 2)
    def _split(t, sep=None):
        need(t, "text", "split")
        return t.split() if sep is None else t.split(need(sep, "text", "split"))

    @reg("join", 1, 2)
    def _join(items, sep=""):
        need(items, "list", "join")
        return fmt(sep).join(fmt(x) for x in items)

    @reg("replace", 3)
    def _replace(t, a, b): return need(t, "text", "replace").replace(fmt(a), fmt(b))

    @reg("starts_with", 2)
    def _starts(t, p): return need(t, "text", "starts_with").startswith(fmt(p))

    @reg("ends_with", 2)
    def _ends(t, p): return need(t, "text", "ends_with").endswith(fmt(p))

    @reg("find", 2)
    def _find(t, p):
        if isinstance(t, list):
            for i, x in enumerate(t):
                if equal(x, p): return i
            return -1
        return need(t, "text", "find").find(fmt(p))

    @reg("lines", 1)
    def _lines(t): return need(t, "text", "lines").splitlines()

    @reg("matches", 2)
    def _matches(t, pattern):
        need(t, "text", "matches")
        try:
            return re.findall(fmt(pattern), t)
        except re.error as e:
            raise EchoError(f"That pattern is not valid: {e}")

    # ---- lists ------------------------------------------------------------
    @reg("numbers", 1, 3)
    def _numbers(a, b=None, step=1):
        """numbers(5) -> [1..5];  numbers(2, 6) -> [2..6];  numbers(0, 10, 5) -> [0, 5, 10]"""
        if b is None: a, b = 1, a
        for v in (a, b, step):
            if not is_num(v): raise EchoError("numbers() needs numbers.")
        if step == 0: raise EchoError("The step cannot be 0.")
        out, i = [], a
        while (i <= b) if step > 0 else (i >= b):
            out.append(norm_num(i)); i += step
            if len(out) > 5_000_000: raise EchoError("That list would be too big.")
        return out

    @reg("sort", 1, 2)
    def _sort(items, fn=None):
        need(items, "list", "sort")
        try:
            if fn is None: return sorted(items)
            return sorted(items, key=lambda x: interp.call(fn, [x]))
        except TypeError:
            raise EchoError("I can only sort a list of all numbers or all text.")

    @reg("reverse", 1)
    def _reverse(x):
        if isinstance(x, str): return x[::-1]
        return list(reversed(need(x, "list", "reverse")))

    @reg("unique", 1)
    def _unique(items):
        out = []
        for x in need(items, "list", "unique"):
            if not any(equal(x, y) for y in out): out.append(x)
        return out

    @reg("first", 1)
    def _first(x):
        if not x: raise EchoError("There is no first item: it is empty.")
        return x[0]

    @reg("last", 1)
    def _last(x):
        if not x: raise EchoError("There is no last item: it is empty.")
        return x[-1]

    @reg("slice", 2, 3)
    def _slice(x, a, b=None):
        if not isinstance(x, (str, list)): raise EchoError("slice works on text or lists.")
        return x[int(a):] if b is None else x[int(a):int(b)]

    @reg("map", 2)
    def _map(fn, items): return [interp.call(fn, [x]) for x in need(items, "list", "map")]

    @reg("filter", 2)
    def _filter(fn, items): return [x for x in need(items, "list", "filter") if truthy(interp.call(fn, [x]))]

    @reg("reduce", 3)
    def _reduce(fn, items, start):
        acc = start
        for x in need(items, "list", "reduce"): acc = interp.call(fn, [acc, x])
        return acc

    @reg("copy", 1)
    def _copy(x): return json.loads(json.dumps(x)) if isinstance(x, (list, dict)) else x

    # ---- maps -------------------------------------------------------------
    @reg("keys", 1)
    def _keys(m): return list(need(m, "map", "keys").keys())

    @reg("values", 1)
    def _values(m): return list(need(m, "map", "values").values())

    @reg("has", 2)
    def _has(m, k): return k in need(m, "map", "has")

    # ---- time -------------------------------------------------------------
    @reg("now", 0)
    def _now(): return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    @reg("today", 0)
    def _today(): return datetime.now().strftime("%Y-%m-%d")

    @reg("clock", 0)
    def _clock(): return time.perf_counter()

    @reg("sleep", 1)
    def _sleep(s):
        time.sleep(min(max(need(s, "number", "sleep"), 0), 3600))

    # ---- files and data ---------------------------------------------------
    def path(p): return p if os.path.isabs(p) else os.path.join(interp.base_dir, p)

    @reg("read_file", 1)
    def _read_file(p):
        try:
            with open(path(need(p, "text", "read_file")), encoding="utf-8-sig") as f: return f.read()
        except FileNotFoundError:
            raise EchoError(f'The file "{p}" does not exist.')

    @reg("write_file", 2)
    def _write_file(p, t):
        with open(path(need(p, "text", "write_file")), "w", encoding="utf-8") as f: f.write(fmt(t))

    @reg("append_file", 2)
    def _append_file(p, t):
        with open(path(need(p, "text", "append_file")), "a", encoding="utf-8") as f: f.write(fmt(t))

    @reg("file_exists", 1)
    def _file_exists(p): return os.path.exists(path(need(p, "text", "file_exists")))

    @reg("list_files", 0, 1)
    def _list_files(p="."): return sorted(os.listdir(path(p)))

    @reg("delete_file", 1)
    def _delete_file(p):
        full = path(need(p, "text", "delete_file"))
        if not os.path.isfile(full): raise EchoError(f'"{p}" is not a file.')
        os.remove(full)

    def jsonable(x):
        if isinstance(x, (Function, Builtin)): raise EchoError("A function cannot be saved as JSON.")
        if isinstance(x, list): return [jsonable(v) for v in x]
        if isinstance(x, dict): return {str(k): jsonable(v) for k, v in x.items()}
        return x

    @reg("to_json", 1, 2)
    def _to_json(x, pretty=False): return json.dumps(jsonable(x), indent=2 if pretty else None, ensure_ascii=False)

    @reg("from_json", 1)
    def _from_json(t):
        try:
            return json.loads(need(t, "text", "from_json"))
        except json.JSONDecodeError as e:
            raise EchoError(f"That is not valid JSON: {e}")

    # ---- cyber tools (defensive / learning) --------------------------------
    @reg("sha256", 1)
    def _sha256(t): return hashlib.sha256(fmt(t).encode()).hexdigest()

    @reg("sha1", 1)
    def _sha1(t): return hashlib.sha1(fmt(t).encode()).hexdigest()   # legacy: for learning only

    @reg("md5", 1)
    def _md5(t): return hashlib.md5(fmt(t).encode()).hexdigest()     # legacy: for learning only

    @reg("hmac_sha256", 2)
    def _hmac(key, t): return hmac.new(fmt(key).encode(), fmt(t).encode(), hashlib.sha256).hexdigest()

    @reg("file_hash", 1)
    def _file_hash(p):
        h = hashlib.sha256()
        try:
            with open(path(need(p, "text", "file_hash")), "rb") as f:
                while block := f.read(1 << 20): h.update(block)
        except FileNotFoundError:
            raise EchoError(f'The file "{p}" does not exist.')
        return h.hexdigest()

    @reg("base64_encode", 1)
    def _b64e(t): return base64.b64encode(fmt(t).encode()).decode()

    @reg("base64_decode", 1)
    def _b64d(t):
        try:
            return base64.b64decode(need(t, "text", "base64_decode").encode(), validate=True).decode("utf-8", "replace")
        except Exception:
            raise EchoError("That is not valid base64 text.")

    @reg("token", 0, 1)
    def _token(n=16):
        if not is_num(n) or not 1 <= n <= 1024: raise EchoError("token(n) needs a number from 1 to 1024.")
        return secrets.token_urlsafe(int(n))

    @reg("password_strength", 1)
    def _pw(pw):
        need(pw, "text", "password_strength")
        problems = []
        if len(pw) < 12: problems.append("use at least 12 characters")
        if not re.search(r"[a-z]", pw): problems.append("add a lowercase letter")
        if not re.search(r"[A-Z]", pw): problems.append("add an uppercase letter")
        if not re.search(r"\d", pw): problems.append("add a digit")
        if not re.search(r"[^\w\s]", pw): problems.append("add a symbol")
        if pw.lower() in {"password", "12345678", "qwerty123", "letmein", "admin123"} or len(set(pw)) < 4:
            problems.append("this is guessable")
        score = max(0, 5 - len(problems))
        rating = ["very weak", "very weak", "weak", "okay", "good", "strong"][score]
        return {"score": score, "rating": rating, "problems": problems}

    @reg("port_open", 2, 3)
    def _port_open(host, port, timeout=0.5):
        if fmt(host) not in LOCAL_HOSTS:
            raise EchoError("Echo only checks ports on your own machine (127.0.0.1 or localhost).",
                            hint="Only test systems you own or have written permission to test.")
        if not is_num(port) or not 0 < port < 65536:
            raise EchoError("A port is a number from 1 to 65535.")
        s = socket.socket()
        s.settimeout(timeout)
        try:
            return s.connect_ex(("127.0.0.1", int(port))) == 0
        finally:
            s.close()

    @reg("env", 1)
    def _env(name): return os.environ.get(fmt(name))
