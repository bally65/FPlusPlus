#!/usr/bin/env python3
"""All counts and latencies refer to fresh invocations, including process start."""
from pathlib import Path
import subprocess as sp, csv, random, time, argparse, os, tempfile

root=Path(__file__).resolve().parents[4]
def run():
    ap=argparse.ArgumentParser()
    ap.add_argument('--directory',type=Path,help='trusted directory of previously built executables')
    ap.add_argument('--runs',type=int,default=16)
    ap.add_argument('--modes',nargs='+',default=['debug','cpu','llvm','incremental','lto'])
    ap.add_argument('csv',type=Path)
    opt=ap.parse_args()
    if opt.runs<1:ap.error('runs must be positive')
    with tempfile.TemporaryDirectory()as folder,opt.csv.open('x') as f:
        wr=csv.writer(f,lineterminator='\n')
        wr.writerow(['mode','run','workers','messages','wall_ms','result'])
        for mode in opt.modes:
            if mode not in ['debug','cpu','llvm','incremental','lto']:ap.error("unknown backend")
            exe=(opt.directory or Path(folder))/('tasks-'+mode)
            if not opt.directory:
                sp.run([root/'fpp','build',root/'compiler/fxx/tests/system/thread_cases.fplus',
                        '--'+mode,'--system','-o',exe],check=True)
            rng=random.Random(288)
            count=0
            for j in range(opt.runs):
                workers=rng.choice([1,2,3,4,8,16,24,30])
                items=rng.choice([100,1000,2000,8000,20000])
                start=time.perf_counter_ns()
                p=sp.run([exe,str(workers),str(items)],capture_output=True,text=True,timeout=35)
                ms=(time.perf_counter_ns()-start)*1.e-6
                good=p.returncode==0 and p.stdout.strip()=='threads-pass'
                wr.writerow([mode,j+1,workers,items,f"{ms:.3f}",int(good)])
                f.flush()
                if not good: raise AssertionError((mode,j+1,workers,items,p.returncode,p.stdout[:360],p.stderr[:540]))
                count+=items
            print('PASS',mode,opt.runs,'runs',count,'channel records',flush=True)
if __name__=='__main__':run()
