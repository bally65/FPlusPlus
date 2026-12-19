"""Compare matched C++ and F++ translation units and one real source edit."""
from pathlib import Path
import argparse,csv,hashlib,json,os,random,re,shutil,subprocess as sp,sys,time,platform,tempfile
from concurrent.futures import ThreadPoolExecutor
import math

HERE=Path(__file__).resolve().parent
FPP=HERE.parents[1]/"fpp"
CXX=os.environ.get("CXX","clang++")
FLAGS=["-std=c++17","-O3","-ffp-contract=off","-fno-fast-math"]
PROFILE=dict(FPP_MAX_MODULES="1024",FPP_MAX_NODES="10000000",FPP_MAX_STEPS="8000000",
             FPP_MAX_LINE_BYTES="1048576",FPP_MAX_ELEMENTS="268435456",FPP_MAX_RANK="256")


def digest(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def check_tree(project):
    for line in (project/"source.sha256").read_text().splitlines():
        key,name=line.split("  ",1)
        if digest(project/name)!=key:raise ValueError(f"unexpected change to {name}")


def compiled(cmd,log,cwd,env):
    started=time.perf_counter_ns()
    with log.open("wb")as out:
        p=sp.run(list(map(str,cmd)),cwd=cwd,env=env,stdout=out,stderr=sp.STDOUT,timeout=21600)
    if p.returncode:
        raise RuntimeError((log.name,p.returncode,log.read_text(errors="replace")[-1800:]))
    return time.perf_counter_ns()-started


def host_digest(env):
    exe=sp.check_output([FPP,"compiler-path"],env=env,text=True).rstrip("\n")
    return digest(Path(exe))


def prep(project,work,env,jobs):
    check_tree(project)
    work.mkdir(parents=True,exist_ok=False)
    for name in ["fpp","cpp"]:
        shutil.copytree(project/name,work/name)
    pkg=work/"package"
    pkg.mkdir()
    shutil.move(work/"fpp/primitives.fplus",pkg/"primitives.fplus")
    shutil.copyfile(project/"COPYING",pkg/"LICENSE")
    (pkg/"fpp.pkg").write_text("package xc_primitives 1.0.0\nlicense MPL-2.0\nmodule primitives\n")
    (work/"fpp/fpp.pkg").write_text("package xc_eval 1.0.0\nlicense MPL-2.0\nrequire xc_primitives 1.0.0\n")
    compiled([FPP,"pack",pkg,"--registry",work/"catalog"],work/"pack.log",work,env)
    compiled([FPP,"lock",work/"fpp","--registry",work/"catalog"],work/"lock.log",work,env)
    (work/"catalog").rename(work/"disconnected")
    compiled([FPP,"verify",work/"fpp"],work/"verify.log",work,env)
    warm=work/"warm.fplus"
    warm.write_text("print(0)\n")
    compiled([FPP,"check",warm],work/"prepare.log",work,env)
    versions={}
    for name in [CXX,os.environ.get("FC","gfortran"),FPP]:
        versions[Path(name).name]=sp.check_output([name,"--version"],text=True,env=env).splitlines()[0]
    metadata=dict(system=platform.system(),release=platform.release(),machine=platform.machine(),
                  versions=versions,fpp=["--locked","--offline","--incremental","--stats","--jobs",str(jobs)],
                  environment=PROFILE,cpp=FLAGS,jobs=jobs,
                  ordering="one language at a time, alternating first language by trial number",
                  driver_sha256=digest(FPP.parent/"compiler/fxx/fpp"),
                  frontend_sha256=host_digest(env),
                  project_hash=digest(project/"source.sha256"),lock_digest=digest(work/"fpp/fpp.lock"))
    (work/"environment.json").write_text(json.dumps(metadata,indent=2)+"\n")
    print("PREPARED",metadata,flush=True)


def build_cpp(work,cache,tag,env,jobs):
    src=work/"cpp";name=work/("cpp-"+tag)
    directory=cache/"cpp"
    directory.mkdir(parents=True,exist_ok=True)
    state=directory/"state.json"
    stamp=json.loads(state.read_text()) if state.exists() else {}
    files=sorted(src.glob("*.cpp"))
    inputs={p.name:digest(p) for p in src.glob("*.hpp")}
    rebuilt=[]
    objects=[]
    queue=[]
    for file in files:
        deps=re.findall(r'^#include "([^"]+)"',file.read_text(),re.M)
        key=hashlib.sha256((" ".join([CXX,*FLAGS,digest(file),*[inputs[p]for p in deps]])).encode()).hexdigest()
        obj=directory/(file.stem+".o")
        if stamp.get(file.name)!=key or not obj.exists() or stamp.get(obj.name)!=digest(obj):
            queue.append((file,obj,key))
            rebuilt.append(file.name)
        objects.append(obj)
    def compile_one(spec):
        file,obj,key=spec
        compiled([CXX,*FLAGS,"-c",file.name,"-o",obj],directory/(file.stem+".log"),src,env)
        return file,obj,key,digest(obj)
    if queue:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for file,obj,key,checksum in pool.map(compile_one,queue):
                stamp[file.name]=key
                stamp[obj.name]=checksum
    executable=directory/"program"
    if rebuilt or not executable.exists() or digest(executable)!=stamp.get("output"):
        compiled([CXX,*FLAGS,*objects,"-o",executable],directory/"link.log",src,env)
        stamp["output"]=digest(executable)
    state.write_text(json.dumps(stamp,indent=2)+"\n")
    shutil.copy2(executable,name)
    return name,len(rebuilt),len(files)-len(rebuilt),";".join(rebuilt)


def build_fpp(work,cache,tag,env,jobs):
    name=work/("fpp-"+tag)
    log=work/("fpp-"+tag+".log")
    compiled([FPP,"build","main.fplus","--incremental","--locked","--offline","--stats","--jobs",str(jobs),"-o",name],log,work/"fpp",
             {**env,"FPLUS_BUILD_DIR":str(cache/"fpp")})
    text=log.read_text()
    result=re.search(r"compiled=(\d+) reused=(\d+)",text)
    if not result:raise ValueError("missing compiler statistics")
    mapping={m[1]:Path(m[2]).name for m in re.finditer(r"fpp: source (\S+) \S+ (.+)",text)}
    changes=[mapping.get(part,part) for part in re.findall(r"fpp: module build (\S+)",text)]
    return name,int(result[1]),int(result[2]),";".join(changes)


def env_for(d):
    return {**os.environ,**PROFILE,"FPLUS_BUILD_DIR":str(d.resolve()/"toolchain"),
            "LC_ALL":"C","TZ":"UTC","SOURCE_DATE_EPOCH":"1704067200"}


def sample(command,case):
    p=sp.run([command,case],text=True,capture_output=True,timeout=600)
    if p.returncode:raise RuntimeError((command,p.stderr[-1500:]))
    first=p.stdout.strip().splitlines()[0].split()
    if first[0]!="k0":raise ValueError(first[:3])
    return float(first[1])


def edit_first(work,delta):
    paths=[work/"fpp/unit000.fplus",work/"cpp/unit000.cpp"]
    saved=[p.read_bytes()for p in paths]
    before=[b"    answer[0]=vf\n",b"  out[0] = f;\n"]
    after=[f"    answer[0]=vf+f64({delta})\n".encode(),f"  out[0] = f + {delta};\n".encode()]
    for p,s,a,b in zip(paths,saved,before,after):
        if a not in s:raise ValueError("first output mapping changed")
        p.write_bytes(s.replace(a,b,1))
    return list(zip(paths,saved))


def collect(project,work,inputs,count,start,jobs):
    if count<1 or start<1 or not (1<=jobs<=64):
        raise ValueError("expected a positive trial count, start and 1 to 64 workers")
    env=env_for(work)
    if not work.exists():prep(project,work,env,jobs)
    check_tree(project)
    config=json.loads((work/"environment.json").read_text())
    if digest(project/"source.sha256")!=config["project_hash"]:
        raise ValueError("project digest changed")
    if config["jobs"]!=jobs or config["cpp"]!=FLAGS or config["environment"]!=PROFILE:
        raise ValueError("build settings changed")
    if host_digest(env)!=config["frontend_sha256"] or digest(FPP.parent/"compiler/fxx/fpp")!=config["driver_sha256"]:
        raise ValueError("compiler changed")
    if digest(work/"fpp/fpp.lock")!=config["lock_digest"]:
        raise ValueError("lockfile changed")
    for source in ["fpp","cpp"]:
        for path in (project/source).iterdir():
            installed=work/source/path.name
            if path.name=="primitives.fplus":continue
            if digest(installed)!=digest(path):raise ValueError("trial sources changed")
    first_input=(inputs/"test1.csv").resolve()
    store=work/"builds.csv"
    if start==1 and store.exists():
        raise FileExistsError("select a new output directory or resume with --start")
    if start>1:
        with store.open() as stream: previous=list(csv.DictReader(stream))
        if len(previous)!=6*(start-1) or int(previous[-1]["trial"])!=start-1:
            raise ValueError("resume after the last completed trial")
    for trial in range(start,start+count):
        cache=work/f"trial-{trial}"
        cache.mkdir()
        target=cache/"fpp"
        target.mkdir()
        shutil.copytree(work/"toolchain/tools-v2",target/"tools-v2",symlinks=True)
        runs=[]
        sample_values={}
        delta=trial*0.125
        saved=None
        try:
            for phase in ("full","unchanged","edit"):
                if phase=="edit":
                    saved=edit_first(work,delta)
                languages=["fpp","cpp"] if trial%2 else ["cpp","fpp"]
                for language in languages:
                    name=f"{trial}-{phase}"
                    callback=build_fpp if language=="fpp" else build_cpp
                    print("BEGIN",trial,language,phase,flush=True)
                    start_ns=time.perf_counter_ns()
                    path,miss,hit,files=callback(work,cache,name,env,jobs)
                    elapsed=time.perf_counter_ns()-start_ns
                    observed=sample(path,first_input)
                    if not math.isfinite(observed):
                        raise ValueError("first output must be finite")
                    if phase=="full":
                        sample_values[language]=observed
                        if len(sample_values)==2 and abs(sample_values["fpp"]-sample_values["cpp"])>1e-12:
                            raise ValueError("reference changed")
                    else:
                        expected=sample_values[language]+(delta if phase=="edit" else 0)
                        if abs(observed-expected)>1e-12:raise ValueError((language,phase,observed,expected))
                    row=dict(trial=trial,jobs=jobs,language=language,phase=phase,elapsed_ns=elapsed,
                             bytes=path.stat().st_size,output_sha256=digest(path),compiled=miss,reused=hit,
                             edited_value=observed,units=files)
                    runs.append(row)
                    if phase=="edit" and miss!=1:raise RuntimeError(("expected one changed unit",miss,files[:300]))
                    if phase=="unchanged" and miss!=0:raise RuntimeError("unexpected rebuild")
                    print("END",trial,language,phase,round(elapsed/1e9,4),"seconds",miss,"compiled",hit,"reused",flush=True)
                    if phase!="full" or trial!=1:path.unlink()
            with store.open("a",newline="")as file:
                writer=csv.DictWriter(file,fieldnames=list(runs[0]),lineterminator="\n")
                if file.tell()==0:writer.writeheader()
                writer.writerows(runs)
        finally:
            if saved:
                for p,s in saved:p.write_bytes(s)
        # Compiler products belong to this trial only. Keep the first pair
        # of unmodified executables for independent numerical comparison.
        shutil.rmtree(cache)
    print("FINISHED",start,count,flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for name in ["project","work","inputs"]:
        ap.add_argument(name,type=Path)
    ap.add_argument("--trials",type=int,default=1)
    ap.add_argument("--start",type=int,default=1)
    ap.add_argument("--jobs",type=int,default=1)
    opts=ap.parse_args()
    collect(opts.project.resolve(),opts.work.resolve(),opts.inputs.resolve(),opts.trials,opts.start,opts.jobs)
