#!/usr/bin/env python3
"""Run only owned loopback fixtures, with paired independent process starts."""
from pathlib import Path
import hashlib,csv,os,time,statistics,subprocess as sp,sys,tempfile,random,json,signal,platform,math,gzip,shutil
from argparse import ArgumentParser
root=Path(__file__).resolve().parents[2]
here=Path(__file__).resolve().parent

def build(d):
    for label,mode in [('fpp','cpu'),('llvm','llvm'),('lto','lto')]:
        sp.run([root/'fpp','build',root/'examples/server/main.fplus','--services','--'+mode,'-o',d/label],check=True)
    key=hashlib.sha256((here/'lookup.c').read_bytes()).hexdigest()[:12]
    env={**os.environ,"CGO_CFLAGS":"-O3 -DBENCH_LOOKUP_VERSION=0x"+key}
    sp.run(['go','build','-trimpath','-o',d/'go','./go/server.go'],cwd=here,check=True,env=env)
    sp.run(['go','build','-trimpath','-o',d/'load','./client/check.go'],cwd=here,check=True)
    sp.run(['cargo','build','--locked','--release','--target-dir',d/'target'],check=True,cwd=here/'rust')
    shutil.copy2(d/'target/release/fpp-http-reference',d/'rust')

def trial(d,backend,n,workload,repeats,save):
    ready=d/'ready'
    failure=d/'error'
    start=time.perf_counter_ns()
    args=[d/backend,ready]
    native=backend not in ['go','rust']
    if native:args+=[str((repeats+24)*n),'256','15000']
    with failure.open('w') as errors:
        proc=sp.Popen(args,stderr=errors,stdout=sp.PIPE,text=True,env={**os.environ,"GOMAXPROCS":"1","OMP_NUM_THREADS":"1"})
        try:
            limit=time.monotonic()+20
            while True:
                if proc.poll()!=None or time.monotonic()>limit:
                    raise RuntimeError((args,failure.read_text()[-550:]))
                if ready.exists() and ready.read_text().strip():break
                time.sleep(.001)
            startup=(time.perf_counter_ns()-start)*1.e-6
            port=ready.read_text().strip()
            ready.unlink()
            load=sp.run([d/'load',port,str(n),str(repeats),workload,d/'times'],text=True,
                        capture_output=True,timeout=60,env={**os.environ,'GOMAXPROCS':'4'})
            if load.returncode:raise RuntimeError((backend,load.stdout,load.stderr[-750:],failure.read_text()[-400:]))
            stats=json.loads(load.stdout)
            assert stats['Failures']==0 and stats['Requests']==n*repeats and stats['Clients']==n
            raw=(d/'times').read_bytes()
            assert len(raw)==8*stats['Requests']
            if save is not None:save.write(raw)
            if not native:proc.terminate()
            end=time.monotonic()+5
            while True:
                pid,status,usage=os.wait4(proc.pid,os.WNOHANG)
                if pid:break
                if time.monotonic()>=end:raise TimeoutError("server failed to finish")
                time.sleep(.001)
            proc.returncode=os.waitstatus_to_exitcode(status)
            if native:
                assert proc.returncode==0,(proc.returncode,failure.read_text()[-400:])
                service=json.loads(proc.stdout.read())
                assert service['completed']==(24+repeats)*n and service['queued']==service['failed']==0,service
            stats['startup_ms']=round(startup,4)
            stats['server_cpu_ms']=round((usage.ru_utime+usage.ru_stime)*1000,4)
            stats['rss_bytes']=usage.ru_maxrss*(1 if sys.platform=='darwin' else 1024)
            return stats
        finally:
            if proc.poll()==None:
                proc.kill()
                proc.wait()

def summarize(results,trials):
    data=list(csv.DictReader((results/'runs.csv').open()))
    allmethods=list(dict.fromkeys(r['method']for r in data))
    tasks=sorted({(int(r['Clients']),r['case']) for r in data})
    with (results/'summary.csv').open('w')as h:
        w=csv.writer(h,lineterminator='\n')
        w.writerow("clients case method n rps p50_us p99_us p999_us max_us rss_mib fastest_server best_p99_server paired_rps low_rps high_rps paired_p99 low_p99 high_p99 failures".split())
        for n,case in tasks:
            def values(m,k):
                return [float(r[k])for r in data if r['method']==m and int(r['Clients'])==n and r['case']==case]
            def med(m,k):return statistics.median(values(m,k))
            rps=max(['go','rust'],key=lambda k:med(k,'RPS'))
            tail=min(['go','rust'],key=lambda k:med(k,'P99'))
            for method in sorted(allmethods):
                a=values(method,'RPS')
                assert len(a)==trials
                rs=sorted(g/b for g,b in zip(a,values(rps,'RPS')))
                ps=sorted(g/b for g,b in zip(values(method,'P99'),values(tail,'P99')))
                i=int(trials>=10)
                w.writerow([n,case,method,trials,*[med(method,k)for k in ('RPS','P50','P99','P999')],
                            max(values(method,'Worst')),med(method,'rss_bytes')/(1024*1024),rps,tail,
                            statistics.median(rs),rs[i],rs[-1-i],statistics.median(ps),ps[i],ps[-1-i],int(sum(values(method,'Failures')))])
                print(f"{n} {case} {method} {med(method,'RPS'):.0f}/s p99={med(method,'P99'):.2f} us rel {statistics.median(rs):.3f}x p99 {statistics.median(ps):.3f}x")

if __name__=='__main__':
    ap=ArgumentParser()
    ap.add_argument('output',type=Path)
    ap.add_argument('--built',type=Path)
    ap.add_argument('--trials',type=int,default=10)
    ap.add_argument('--seed',type=int,default=521379)
    ap.add_argument('--include-all',action='store_true')
    ap.add_argument('--requests',type=int,default=8192)
    ap.add_argument('--clients',nargs='+',type=int,default=[1,16,64])
    a=ap.parse_args()
    assert a.trials>=1 and a.requests>=128
    results=a.output.resolve();results.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        if a.built:
            for label in ['fpp','go','rust','load','llvm','lto']:
                if (a.built/label).exists():shutil.copy2(a.built/label,d/label)
        else: build(d)
        methods=['go','rust','fpp']+(['llvm','lto']if a.include_all else [])
        rng=random.Random(a.seed)
        with (results/'runs.csv').open('w')as fh,gzip.open(results/'latencies.i64le.gz','wb',compresslevel=3) as times:
            writer=None
            for i in range(1,1+a.trials):
                order=[(m,n,task)for n in a.clients for task in ['health','query']for m in methods]
                rng.shuffle(order)
                for m,n,task in order:
                    row=trial(d,m,n,task,max(1,a.requests//n),times)
                    row={'trial':i,'method':m,'case':task,**row}
                    if writer==None:
                        writer=csv.DictWriter(fh,fieldnames=list(row),lineterminator='\n')
                        writer.writeheader()
                    writer.writerow(row);fh.flush()
                print("PASS",i,flush=True)
    summarize(results,a.trials)
