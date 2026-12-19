#!/usr/bin/env python3
from pathlib import Path
import argparse,subprocess as sp,csv,tempfile,statistics,math,sys,platform,time,re,random,gzip,io
root=Path(__file__).resolve().parents[2]
fpp=root/'fpp'
here=Path(__file__).resolve().parent
samples=10000
def quant(data,p):return sorted(data)[math.ceil(len(data)*p)-1]
def wall(cmd):
    started=time.perf_counter_ns()
    r=sp.run(cmd,text=True,capture_output=True,check=True)
    return r,(time.perf_counter_ns()-started)/1.e6
def run():
    args=argparse.ArgumentParser()
    args.add_argument("out",type=Path)
    args.add_argument("--llvm",action="store_true")
    opt=args.parse_args()
    out=opt.out.resolve()
    out.mkdir()
    flags=["cpu"]+(["llvm"] if opt.llvm else [])
    with tempfile.TemporaryDirectory() as tmp,(out/'trials.csv').open("w")as scores,gzip.open(out/"times.csv.gz","wt")as raw:
        d=Path(tmp)
        targets=[]
        for mode in flags:
            exe=d/mode
            sp.run([fpp,"build",here/"alloc.fplus","--system","--"+mode,"-o",exe],check=True)
            targets.extend([(mode,'direct',exe),(mode,'pool',exe)])
        data=csv.writer(raw,lineterminator="\n")
        data.writerow(['trial','backend','policy','index','bytes','nanoseconds'])
        writer=csv.writer(scores,lineterminator="\n")
        writer.writerow("trial backend policy requests allocations hits peak_live_bytes pool_bytes init_us loop_us first_ns p50_ns p99_ns p999_ns max_ns wall_ms peak_rss_bytes".split())
        rng=random.Random(74111)
        expected=sum(i%256 for i in range(samples))
        for i in range(1,11):
            rng.shuffle(targets)
            for mode,policy,exe in targets:
                tmpcsv=d/'iteration.csv'
                line=[str(exe),str(samples),str(int(policy=="pool")),str(tmpcsv)]
                if sys.platform=="darwin":line=['/usr/bin/time','-l',*line]
                r,ms=wall(line)
                rss=re.search(r"(\d+)\s+maximum resident set size",r.stderr)
                label,*nums=r.stdout.split()
                setup,loop,req,alloc,hits,peak,hold,total=map(int,nums)
                assert label=='summary' and samples==req and total==expected
                with tmpcsv.open()as stream:
                    values=[tuple(int(float(v)) for v in row)for row in csv.reader(stream)]
                tmpcsv.unlink()
                assert len(values)==samples and all(size==512*(1<<(j%7))and t>=0 for j,(size,t)in enumerate(values))
                for j,pair in enumerate(values):data.writerow([i,mode,policy,j,*pair])
                t=[v[1] for v in values]
                if t.count(0)>len(t)//100:raise ValueError("clock resolution is too coarse")
                writer.writerow([i,mode,policy,req,alloc,hits,peak,hold,setup/1000,loop/1000,t[0],
                                 quant(t,.50),quant(t,.99),quant(t,.999),max(t),round(ms,3),int(rss[1])if rss else ""])
                scores.flush()
            print("PASS",i,flush=True)
    rows=list(csv.DictReader(open(out/'trials.csv')))
    with (out/'summary.csv').open('w')as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(["backend","policy","metric","median","second_lowest","second_highest","worst"])
        for mode,policy,_ in sorted(targets):
            for key in list(rows[0])[3:]:
                v=sorted(float(r[key])for r in rows if r['backend']==mode and r['policy']==policy and r[key])
                if not v:continue
                assert len(v)==10
                w.writerow([mode,policy,key,statistics.median(v),v[1],v[8],v[-1]])
if __name__=='__main__':run()
