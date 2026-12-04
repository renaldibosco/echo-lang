"""Run:  python tests/run_tests.py     (add --update to rewrite expected outputs)"""
import glob
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EC = os.path.join(ROOT, "ec.py")
SKIP_EXAMPLES = {"12_cyber_local_ports.echo", "15_guessing_game.echo", "17_calculator.echo", "18_rock_paper_scissors.echo", "19_command_tool.echo"}   # need ports / keyboard input
update = "--update" in sys.argv


def run(path, cwd):
    p = subprocess.run([sys.executable, EC, path], capture_output=True, text=True, cwd=cwd, timeout=60,
                       encoding="utf-8")
    return p.returncode, p.stdout, p.stderr


passed = failed = 0


def report(ok, name, detail=""):
    global passed, failed
    if ok:
        passed += 1
        print(f"  ok    {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}\n{detail}")


cases = os.path.join(ROOT, "tests", "cases")
print("tests/cases")
for path in sorted(glob.glob(os.path.join(cases, "*.echo"))):
    name = os.path.basename(path)
    base = path[:-5]
    code, out, err = run(name, cases)
    if os.path.exists(base + ".err"):                      # programs that must fail
        needle = open(base + ".err", encoding="utf-8").read().strip()
        report(code == 1 and needle in err, name, f"    exit={code}\n    stderr={err}")
    else:
        if update:
            open(base + ".out", "w", encoding="utf-8").write(out)
        expected = open(base + ".out", encoding="utf-8").read() if os.path.exists(base + ".out") else None
        report(code == 0 and out == expected, name, f"    exit={code}\n    got:\n{out}\n    stderr={err}")

print("examples")
ex = os.path.join(ROOT, "examples")
for path in sorted(glob.glob(os.path.join(ex, "*.echo"))):
    name = os.path.basename(path)
    if name in SKIP_EXAMPLES:
        continue
    golden = os.path.join(ROOT, "tests", "golden_" + name[:-5] + ".out")
    code, out, err = run(name, ex)
    if update:
        open(golden, "w", encoding="utf-8").write(out)
    expected = open(golden, encoding="utf-8").read() if os.path.exists(golden) else None
    report(code == 0 and out == expected, name, f"    exit={code}\n    got:\n{out}\n    stderr={err}")

print("cli")
for args in (["--version"], ["--check", os.path.join(ex, "01_hello.echo")], ["--tokens", os.path.join(ex, "01_hello.echo")],
             ["--ast", os.path.join(ex, "01_hello.echo")], ["-e", "show 1 + 1"]):
    p = subprocess.run([sys.executable, EC] + args, capture_output=True, text=True, timeout=30, encoding="utf-8")
    report(p.returncode == 0 and p.stdout.strip() != "", "ec " + " ".join(os.path.basename(a) for a in args),
           p.stderr)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
