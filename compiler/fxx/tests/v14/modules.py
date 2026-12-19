#!/usr/bin/env python3
"""Exercise module cache reuse, source invalidation and artifact corruption."""
from pathlib import Path
import csv,os,re,shutil,sys,subprocess as sp,tempfile,time,hashlib
from concurrent.futures import ThreadPoolExecutor

root=Path(__file__).resolve().parents[4]
compiler=root/"fpp"
main='''import math_a as left
import math_b as right
print(right.total(left.apply_to(int_arg(1))))
'''
a='''def apply_to(x: i64) -> i64:
    return x+1
'''
b='''def total(n: i64) -> i64:
    acc = i64(0)
    for j in range(n):
        acc = acc+i64(j)
    return acc
'''
def suite(directory,mode,run,stress):
    directory.mkdir()
    src=directory/"main.fplus"
    one=directory/"math_a.fplus"
    two=directory/"math_b.fplus"
    for f,t in zip([src,one,two],[main,a,b]):f.write_text(t)
    cache=directory/"project cache"
    cache.mkdir()
    env={**os.environ,"FPLUS_BUILD_DIR":str(cache)}
    rows=[]
    def check(op,answer,want,hit=False,extra=""):
        exe=directory/("app"+extra)
        t=time.perf_counter_ns()
        result=sp.run([compiler,"build",src,"--stats","--"+mode,"-o",exe],cwd=directory,env=env,
                      capture_output=True,text=True)
        build=(time.perf_counter_ns()-t)/1.e6
        assert result.returncode==0,result.stderr
        log=result.stderr
        rebuilt=re.findall(r'fpp: module build (\S+) ',log)
        reused=re.findall(r'fpp: module hit (\S+) ',log)
        assert set(rebuilt)==set(want),(op,rebuilt,want,log)
        assert len(rebuilt)+len(reused)==4,log
        if hit: assert "module link hit" in log,log
        start=time.perf_counter_ns()
        stdout=sp.check_output([exe,"4"],cwd=directory)
        elapsed=(time.perf_counter_ns()-start)/1.e6
        assert int(stdout)==answer,(op,stdout,answer)
        rows.append((run,mode,op,round(build,3),round(elapsed,3),len(rebuilt),len(reused),exe.stat().st_size,answer))
        return log
    all_units=['api.o','part2.o','part3.o','main.o']
    # The compiler itself is already built. Only the module cache is cold.
    bank=Path(os.environ.get("FPLUS_BUILD_DIR",compiler.parent/"compiler/fxx/build/v1"))/"tools-v2"
    if bank.is_dir():shutil.copytree(bank,cache/"tools-v2",symlinks=True)
    check("cold",10,all_units)
    check("unchanged",10,[],True)
    one.write_text(a.replace('x+1','x+x+2'))
    change=check("one_body",45,["part2.o"])
    check("new_warm",45,[],True)
    if stress:
        key=re.search(r'fpp: module build part2.o ([0-9a-f]+)',change).group(1)
        (cache/"modules"/(key+".part2.o")).write_bytes(b'damaged')
        check("corrupted",45,["part2.o"])
        src.write_text(main.replace("int_arg(1)","int_arg(1)+1"))
        check("entry",66,["main.o"])
        two.write_text(b+"\ndef public(x: f64) -> f64:\n    return x*2\n")
        check("abi",66,all_units)
        two.write_text(b+"\ndef public(x: f64) -> f64:\n    return missing\n")
        bad=sp.run([compiler,"build",src,"--"+mode,"-o",directory/"bad"],env=env,capture_output=True)
        assert bad.returncode and b"undefined variable" in bad.stderr and not (directory/"bad").exists()
        two.write_text(b)
        one.write_text(a)
        src.write_text(main)
        with ThreadPoolExecutor(max_workers=3)as pool:
            list(pool.map(lambda j:check(f"concurrent-{j}",10,[],True,str(j)),range(3)))
    return rows

def run():
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("--runs",type=int,default=1)
    ap.add_argument("--csv",type=Path)
    opt=ap.parse_args()
    assert opt.runs>0
    with tempfile.TemporaryDirectory(prefix="F++ modules 測試 ") as folder:
        d=Path(folder)
        sp.run([compiler,"check",root/"examples/json_roundtrip.fplus"],check=True,stdout=sp.DEVNULL)
        rows=[]
        for i in range(opt.runs):
            for mode in (["incremental","lto"] if i%2==0 else ["lto","incremental"]):
                rows+=suite(d/f"run-{mode}-{i}",mode,i+1,i==0)
                print("PASS",mode,i+1,rows[-1][2],flush=True)
        if opt.csv:
            with opt.csv.open("x")as f:
                w=csv.writer(f,lineterminator="\n")
                w.writerow("run mode step build_ms launch_ms compiled reused bytes output".split())
                w.writerows(rows)

if __name__=="__main__":run()
