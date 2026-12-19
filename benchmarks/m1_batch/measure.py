"""Compare process-per-job and reused storage on a single M5. This is F++ vs F++ only."""
import argparse, hashlib, json, os, platform, random, statistics, subprocess as sp, tempfile
from pathlib import Path
from time import perf_counter_ns
HERE=Path(__file__).resolve().parent
PROGRAM=HERE/"reuse.fplus"
CONFIG=((32,24),(128,16),(256,8),(512,4))
SEED=20261219
ROUNDS=15
def digest(b): return hashlib.sha256(b).hexdigest()
def require(ok,reason):
    if not ok: raise ValueError(reason)
def collect(n,jobs,exe):
    import numpy as np
    # Integer products and every partial sum fit the source's signed 32-bit domain.
    require(n*999*999<2**31,n)
    result=sp.check_output([exe,str(n),"0",str(jobs),"1"],timeout=120)
    raw=np.fromstring(result,dtype=np.int64,sep=" ").reshape((jobs,n*n+2))
    for job in range(jobs):
        state=42+8191*job
        values=[]
        for k in range(2*n*n):
            state=(state*1103515245+12345)%(2**31)
            values.append(((state>>16)%1999)-999)
        a,b=np.asarray(values,dtype=np.int64).reshape(2,n,n)
        reference=(a @ b).ravel()
        require(np.array_equal(raw[job,:-2],reference),("cell",n,job))
        require(list(raw[job,-2:])==[job,int(reference.sum())],("check",n,job))
    separate=[]
    for job in range(jobs):
        separate.append(sp.check_output([exe,str(n),str(job),"1","1"],timeout=60))
    require(result==b"".join(separate),("single vs batch cells",n))
    return raw[:,-2:].tolist(),digest(result)
def execute(mode,n,jobs,exe,expected):
    output=[]
    rss=[]
    start=perf_counter_ns()
    for job in range(jobs if mode=="single" else 1):
        count=jobs if mode=="batch" else 1
        # Four or fewer dozen short lines. Use a pipe for the checksum and job IDs.
        with sp.Popen([exe,str(n),str(job),str(count),"0"],stdout=sp.PIPE) as p:
            buf=p.stdout.read()
            pid,status,usage=os.wait4(p.pid,0)
            p.returncode=os.waitstatus_to_exitcode(status)
            require(p.returncode==0 and pid==p.pid,"job failure")
            output.append(buf)
            rss.append(usage.ru_maxrss)
    elapsed=perf_counter_ns()-start
    text=b"".join(output)
    require([list(map(int,line.split())) for line in text.splitlines()]==expected,("checksum",n,mode))
    return {"mode":mode,"processes":len(output),"wall_ns":elapsed,"max_child_rss_bytes":max(rss),"summary_sha256":digest(text)}
def schedule():
    rng=random.Random(SEED)
    for rep in range(ROUNDS):
        for n,jobs in rng.sample(CONFIG,len(CONFIG)):
            yield rep,n,jobs,rng.sample(["single","batch"],2)
def check(data):
    require(data["workload_sha256"]==digest(PROGRAM.read_bytes()),"program")
    require(data["rounds"]==ROUNDS and data["seed"]==SEED and data["host"].startswith("Apple M5"),"protocol")
    summary={}
    for row,(trial,n,jobs,order) in zip(data["rows"],schedule(),strict=True):
        require([row["trial"],row["n"],row["jobs"]]==[trial,n,jobs],"shape")
        require([r["mode"] for r in row["measurements"]]==order,"order")
        require(len({r["summary_sha256"]for r in row["measurements"]})==1,"different checksums")
        for r in row["measurements"]:
            require(r["processes"]==(1 if r["mode"]=="batch" else jobs) and min(r["wall_ns"],r["max_child_rss_bytes"])>0,"counters")
    for n,jobs in CONFIG:
        controls=data["verified"][str(n)]
        require(controls["cells"]==n*n*jobs and len(controls["answers"])==jobs and len(controls["output_sha256"])==64,"cell checks")
        pairs=[{t["mode"]:t for t in r["measurements"]} for r in data["rows"] if r["n"]==n]
        require(len(pairs)==ROUNDS,"count")
        ratios=sorted(t["single"]["wall_ns"]/t["batch"]["wall_ns"] for t in pairs)
        summary[str(n)]=dict(jobs=jobs,single_ms=statistics.median(t["single"]["wall_ns"] for t in pairs)/1e6,
            batch_ms=statistics.median(t["batch"]["wall_ns"] for t in pairs)/1e6,
            ratio=statistics.median(ratios),minimum=min(ratios),maximum=max(ratios),
            single_mib=statistics.median(t["single"]["max_child_rss_bytes"] for t in pairs)/2**20,
            batch_mib=statistics.median(t["batch"]["max_child_rss_bytes"] for t in pairs)/2**20)
    return summary
def run(source):
    cpu=sp.check_output(["sysctl","-n","machdep.cpu.brand_string"],text=True).strip()
    require(platform.system()=="Darwin" and cpu.startswith("Apple M5"),"run the timed suite on an Apple M5")
    fpp=source/"fpp"
    info=dict(host=cpu,os=platform.mac_ver()[0],arch=platform.machine(),
              compiler=sp.check_output(["gfortran","--version"],text=True).splitlines()[0],
              rounds=ROUNDS,seed=SEED,workload_sha256=digest(PROGRAM.read_bytes()),
              source_manifest=digest((source/"MANIFEST.sha256").read_bytes()),verified={},rows=[])
    with tempfile.TemporaryDirectory(prefix="m5-batch-") as td:
        tmp=Path(td)
        env={**os.environ,"FPLUS_BUILD_DIR":str(tmp/"build")}
        env.pop("FPP_DISABLE_I32_LOOPS",None)
        exe=tmp/"reuse"
        flags=["--cpu","--std=m1","--deny-unsafe"]
        sp.run([fpp,"emit",PROGRAM,*flags,"-o",tmp/"test.f90"],env=env,check=True)
        emitted=(tmp/"test.f90").read_bytes()
        require(b"end if ! checked i32 matrix" in emitted,"expected guarded loop specialization")
        info["emitted_sha256"]=digest(emitted)
        sp.run([fpp,"build",PROGRAM,*flags,"-o",exe],env=env,check=True)
        for n,jobs in CONFIG:
            answers,proof=collect(n,jobs,exe)
            info["verified"][str(n)]={"answers":answers,"output_sha256":proof,"cells":n*n*jobs}
            print("PASS",n,jobs,n*n*jobs,"cells",flush=True)
            for key in ("single","batch"): execute(key,n,jobs,exe,answers)
        for trial,n,jobs,order in schedule():
            measurements=[execute(key,n,jobs,exe,info["verified"][str(n)]["answers"]) for key in order]
            info["rows"].append({"trial":trial,"n":n,"jobs":jobs,"measurements":measurements})
    info["summary"]=check(info)
    return info
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--source",type=Path)
p.add_argument("--json",required=True,type=Path)
options=p.parse_args()
if options.source:
    data=run(options.source.resolve())
    with options.json.open("x",encoding="utf8") as f:json.dump(data,f,indent=2); f.write("\n")
else:
    data=json.loads(options.json.read_bytes())
require(check(data)==data["summary"],"summary changed")
print(json.dumps(data["summary"],indent=2))
