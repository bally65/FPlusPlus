"""Positive and negative ownership cases, checked with the real front end."""
import argparse
import json
from pathlib import Path
import subprocess as sp
import tempfile

HERE = Path(__file__).resolve().parent
FPP = HERE.parents[2]/"fpp"
NEW = "x=m.allocate_buffer(32,16,0).value\n"
BORROW = NEW+"p=m.borrow(x,0,16).value\n"
DROP = "assert m.release_buffer(x).ok\n"
READ = "assert m.read_byte(p,0).ok\n"


def reject(source, expected, *args):
    p = sp.run([FPP, "check", source, *args, "--diagnostics=json"], text=True, capture_output=True, timeout=60)
    if p.returncode != 1:
        raise RuntimeError((source.name, p.returncode, p.stderr[-500:]))
    try:
        d, = json.loads(p.stderr)
    except Exception as exc:
        raise RuntimeError((source.name, p.stderr[-500:])) from exc
    if d["code"] != "FPP"+str(expected) or d["line"] <= 0:
        raise RuntimeError((source.name, expected, d))
    return [d["code"], d["line"], d["byte_column"]]


def negative(d):
    cases = {
        "escaped": (1601, (HERE/"escaped.fplus").read_text()),
        "after_drop": (1602, BORROW+DROP+READ),
        "alias_drop": (1603, NEW+"y=x\n"+DROP+"assert m.release_buffer(y).ok"),
        "same_result": (1602, "a=m.allocate_buffer(32,16,0)\nx=a.value\n"+DROP+"print(a.value.length)"),
        "readonly_formal": (1603, "def destroy(b: m.Buffer) -> Result[i64]:\n    return m.release_buffer(b)\nprint(0)"),
        "fake": (1604, "a=m.Buffer(1,1000)\nprint(a.length)"),
        "fake_view": (1604, NEW+"v=m.View(x,0,32)\nprint(v.length)\n"+DROP),
        "raw": (1604, "print(m.allocate_raw(8,8,0).value)"),
        "raw_ffi": (1604, 'unsafe extern def example() -> i64 = "example"\nprint(0)'),
        "take_handle": (1604, NEW+"print(x.handle)\n"+DROP),
        "parent": (1604, BORROW+"print(p.base.length)\n"+DROP),
        "leak": (1605, NEW+"print(x.length)"),
        "try_leak": (1605, """def problem() -> Result[i64]:
    a=try(m.allocate_buffer(32,16,0))
    v=try(m.borrow(a,0,32))
    return m.release_buffer(a)
print(0)"""),
        "over_drop": (1603, """def problem() -> Result[i64]:
    a=try(m.allocate_buffer(32,16,0))
    defer m.release_buffer(a)
    return m.release_buffer(a)
print(0)"""),
        "return_guarded": (1601, """def problem() -> Result[m.Buffer]:
    a=try(m.allocate_buffer(32,16,0))
    defer m.release_buffer(a)
    return ok(a)
print(0)"""),
        "branch": (1606, NEW+"if int_arg(1,0):\n    assert m.release_buffer(x).ok\nprint(0)"),
        "loop": (1606, NEW+"for i in range(int_arg(1,2)):\n    assert m.release_buffer(x).ok"),
        "break": (1605, "for i in range(int_arg(1,2)):\n    "+NEW+"    break\n    "+DROP+"print(0)"),
        "out_of_parent": (1607, BORROW+"print(m.subview(p,15,2).ok)\n"+DROP),
        "negative": (1607, NEW+"print(m.borrow(x,-1,5).ok)\n"+DROP),
        "large": (1607, NEW+"print(m.borrow(x,32,1).ok)\n"+DROP),
        "overlap": (1608, BORROW+"q=m.borrow(x,15,10).value\n"+READ+"print(q.length)\n"+DROP),
        "unknown": (1608, BORROW+"q=m.borrow(x,int_arg(1,16),8).value\n"+READ+"print(q.length)\n"+DROP),
        "frozen_parent": (1608, BORROW+"q=m.subview(p,0,3).value\n"+READ+"print(q.length)\n"+DROP),
        "loop_overlap": (1608, BORROW+"for j in range(int_arg(1,3)):\n    "+READ+
                         "    q=m.borrow(x,0,4).value\n    assert m.write_byte(q,0,1).ok\n"+DROP),
        "two_loops": (1608, BORROW+"for j in range(int_arg(1,3)):\n    for t in range(int_arg(1,3)):\n        "+READ+
                      "    q=m.borrow(x,0,4).value\n    assert m.write_byte(q,0,1).ok\n"+DROP),
        "large_offset": (1607, NEW+"print(m.borrow(x,i64(9223372036854775807),2).ok)\n"+DROP),
        "container": (1601, "struct Box:\n    contents: m.View\n"+BORROW+"box=Box(p)\nprint(box.contents.length)\n"+DROP),
        "task": (1604, "import threads as th\n"+NEW+"work=th.Work(0,0,x.handle,0)\nprint(work.context)\n"+DROP),
        "alias_call": (1608, """def read_pair(a: m.View, b: m.View) -> i64:
    return a.length+b.length
"""+BORROW+"print(read_pair(p,p))\n"+DROP),
        "indirect_drop": (1604, NEW+"f=m.release_buffer\nprint(f(x).ok)"),
        "nested_drop": (1602, NEW+"print(m.borrow(x,m.release_buffer(x).value,0).ok)"),
        "closure": (1601, "def length(a: m.View, b: i64) -> i64:\n    return a.length+b\n"+
                    BORROW+"f=bind(length,p)\nprint(f(1))\n"+DROP),
    }
    checks = {}
    for name,(code,body) in cases.items():
        source = d/(name+".fplus")
        source.write_text(("" if name=="escaped" else "import memory as m\n")+body+"\n")
        checks[name] = reject(source, code, "--borrow-check")
    checks["m1_default"] = reject(HERE/"escaped.fplus", 1601, "--std=m1")
    checks["combined"] = reject(HERE/"escaped.fplus", 1601, "--std=m1","--system")
    checks["deny"] = reject(HERE/"valid.fplus", 1404, "--deny-unsafe","--borrow-check")
    (d/"memory.fplus").write_text("def test() -> i64:\n    return 7\n")
    (d/"shadow.fplus").write_text("import memory as m\nprint(m.test())\n")
    checks["shadow"] = reject(d/"shadow.fplus", 1604, "--borrow-check")
    return checks


def execute(d, name, mode, expected):
    flags = ["--system"] if name=="escaped" else ["--borrow-check"]
    exe = d/"test"
    sp.run([FPP, "build", HERE/(name+".fplus"), "--"+mode, *flags, "-o", exe], check=True, timeout=240)
    result = sp.check_output([exe, "4096"], text=True, timeout=60).split()
    if result != expected.split():
        raise ValueError((name, mode, result))
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--modes", nargs="+", default=["cpu"])
    p.add_argument("--json", type=Path)
    p.add_argument("--static-only", action="store_true")
    options = p.parse_args()
    with tempfile.TemporaryDirectory(prefix="fpp-borrow-") as tmp:
        folder = Path(tmp)
        data = {"rejects": negative(folder), "execution": {}}
        print("PASS", len(data["rejects"]), "statically refused programs", flush=True)
        if not options.static_only:
            for backend in options.modes:
                data["execution"][backend] = [
                    execute(folder, "valid", backend, "BORROW-OK 4096"),
                    execute(folder, "checked_range", backend, "DYNAMIC-RANGE-OK"),
                    execute(folder, "escaped", backend, "LIFETIME-OK 4096")]
                print("PASS", backend, "ownership, runtime bounds and legacy generation checks", flush=True)
        if options.json:
            options.json.write_text(json.dumps(data, indent=2)+"\n")
