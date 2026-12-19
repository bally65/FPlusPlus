"""Source-level native debugger and per-statement profiler."""
from pathlib import Path
import subprocess as sp
from tempfile import TemporaryDirectory
import hashlib,csv,sys
ROOT=Path(__file__).resolve().parents[4]
FPP=ROOT/"fpp"
def run(*args,commands="",success=True):
    p=sp.run([FPP,*args],text=True,input=commands,capture_output=True,timeout=90)
    if (p.returncode==0)!=success:
        raise RuntimeError((p.returncode,p.stdout,p.stderr[-2500:]))
    return p

with TemporaryDirectory(prefix="F++ source 偵錯 ")as folder:
    d=Path(folder)
    lib=d/"mathutil.fplus"
    app=d/"main.fplus"
    app.write_text('from mathutil import factorial\nn=int_arg(1,5)\ntext="測試"\nanswer=factorial(n)\nprint(text,answer)\n')
    lib.write_text('def factorial(n: i64) -> i64:\n    if n<=1:\n        return 1\n    smaller=factorial(n-1)\n    return n*smaller\n')
    expected=run("run",app,"--cpu").stdout
    assert expected.split()==["測試","120"]
    data=run("emit",app).stdout
    assert "dbg_pause" not in data and "fpp_profile_enter" not in data
    commands="breakpoints\nwhere\nlocals\np no_such\nclear\nnext\nstep\nwhere\np n\nfinish\np smaller\ncontinue\n"
    p=run("debug",app,"--break","mathutil.fplus:2",commands=commands)
    assert p.stdout==expected
    for term in ["stopped mathutil.fplus:2 depth 1","in factorial at mathutil.fplus:2","in main at main.fplus:4",
                 "n = 5","no matching locals","stopped mathutil.fplus:4 depth 1","stopped mathutil.fplus:2 depth 2",
                 "n = 4","stopped mathutil.fplus:5 depth 1","smaller = 24"]:
        assert term in p.stderr,(term,p.stderr)
    assert p.stderr.count("stopped ")==4,p.stderr
    print("PASS qualified break, step, next, finish, backtrace, locals and release output",flush=True)
    focused=run("debug",app,"--focus","mathutil.fplus:5","--incremental","--jobs","3",
                commands="p n\np smaller\nbt\nclear\ncontinue\n")
    assert "stopped mathutil.fplus:5 depth 4" in focused.stderr,focused.stderr
    assert "n = 2" in focused.stderr and "smaller = 1" in focused.stderr
    assert focused.stderr.count("stopped ")==1 and focused.stdout==expected
    eof=run("debug",app,"--focus","mathutil.fplus:2","--incremental","--jobs","2")
    assert eof.stderr.count("stopped ")==1 and eof.stdout==expected
    invalid=run("debug",app,"--focus","mathutil.fplus:22",success=False)
    assert "no executable statement at debug focus" in invalid.stderr
    run("debug",app,"--focus","mathutil.fplus:2","--break","3",success=False)
    print("PASS focused module breakpoint, no more prompts after EOF and missing source location")
    main=d/"state.fplus"
    main.write_text('title="台北"\nitems=list[i64]()\nitems.append(4)\ngrid=dynamic(ones(3,2))\nprint(title,items[0],grid[1,0])\n')
    p=run("debug",main,"--break","5",commands="locals\ncontinue\n")
    for msg in ("title = 台北","items = length 1","grid = shape 3 2"):
        assert msg in p.stderr,p.stderr
    assert "台北" in p.stdout
    bad=run("debug",app,"--break","0",commands="",success=False)
    assert "expected break" in bad.stderr
    print("PASS text, collection and tensor inspection, invalid break rejected")
    for i in range(1,11):
        report=d/("hot-%d.tsv"%i)
        params=["--memory"] if i%2 else []
        if i==9:params.extend(["--incremental","-j","3"])
        p=run("profile",app,"-o",report,*params,"--",str(i))
        assert p.stdout==run("run",app,"--cpu","--",str(i)).stdout
        with report.open()as stream:
            results=list(csv.DictReader(stream,delimiter="\t"))
        counts={(r["source"],int(r["line"])):int(r["hits"]) for r in results}
        assert counts["mathutil.fplus",2]==i
        assert counts["mathutil.fplus",3]==1
        assert counts["mathutil.fplus",4]==counts["mathutil.fplus",5]==i-1
        assert counts["main.fplus",5]==1
        assert all(int(r["self_ns"])>=0 for r in results)
        if params:
            assert max(int(r["process_peak_bytes"]) for r in results)>0
        else:
            assert "process_peak_bytes" not in results[0]
        before=report.read_bytes()
        run("profile",app,"-o",report,success=False)
        assert report.read_bytes()==before
    print("PASS 10 profiles, exact hit counts and output, 5 memory profiles, 10 overwrite guards")
    if sys.platform=="darwin":
        exe=d/"debug"
        symbols=d/"debug.dwarf"
        run("build",app,"--symbols",symbols,"-o",exe)
        result=sp.check_output(["xcrun","dwarfdump","--uuid",exe,symbols],text=True).splitlines()
        assert len(result)==2 and len(set(line.split()[1]for line in result))==1,result
        run("build",app,"--symbols",symbols,"-o",exe,success=False)
        print("PASS DWARF identity and overwrite guard")
