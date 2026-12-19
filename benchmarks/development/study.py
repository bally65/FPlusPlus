"""Timestamp an interactive paired programming study. No candidate generator."""
import datetime
from pathlib import Path
from itertools import permutations
import collections
import hashlib
import json
import os
import random
import shutil
import subprocess as sp
import sys
import tempfile
import time

from cases import TASKS,examples
from check import LANGUAGES,HERE,FPP,evaluate,environment

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds")


def serialize(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(f):
    return sha(f.read_bytes())


def schedule():
    names=list(permutations(LANGUAGES))*2
    # The three blocks contain four stream/text, four numerical and
    # four algorithmic tasks. No block always gives one language priority.
    rng=random.Random(9381457)
    for _ in range(10000):
        rng.shuffle(names)
        balanced=True
        for k in (0,4,8):
            for position in range(3):
                counts=collections.Counter(x[position] for x in names[k:k+4])
                if len(counts)!=3 or max(counts.values())!=2:balanced=False
        if balanced:break
    else:raise RuntimeError("could not balance language order")
    jobs=[]
    for group,order in zip(TASKS,names,strict=True):
        for position,tag in enumerate(order,1):
            jobs.append(dict(number=len(jobs)+1,task=group["id"],language=tag,position=position))
    for language in LANGUAGES:
        assert collections.Counter(t["position"]for t in jobs if t["language"]==language)=={1:4,2:4,3:4}
    return jobs


def sources():
    return {f:digest(HERE/f)for f in ("tasks.json","cases.py","check.py","study.py","protocol.md")}


def event(root,kind,**data):
    log=root/"steps.jsonl"
    events=read(root)
    prior=events[-1]["checksum"] if events else "0"*64
    value=dict(event=kind,utc=utc(),previous=prior,**data)
    value["checksum"]=sha(serialize(value).encode())
    with log.open("a")as f:
        f.write(serialize(value)+"\n")
        f.flush()
        os.fsync(f.fileno())
    return value


def read(root):
    log=root/"steps.jsonl"
    results=[]
    if log.exists():
        previous="0"*64
        for line in log.read_text().splitlines():
            row=json.loads(line)
            key=row.pop("checksum")
            if sha(serialize(row).encode())!=key or row["previous"]!=previous:
                raise ValueError("unexpected modification to the record")
            row["checksum"]=key
            previous=key
            results.append(row)
    return results


def prepare(root):
    root.mkdir(exist_ok=False)
    for folder in ("accepted","drafts","tries"):
        (root/folder).mkdir()
    case_list=examples(root/"cases")
    assert len(case_list)==240
    for task in TASKS:
        assert len({v["sha256"]for v in case_list if v["task"]==task["id"]})==20
    (root/"cases.json").write_text(serialize(case_list)+"\n")
    (root/"order.json").write_text(serialize(schedule())+"\n")
    versions={}
    with tempfile.TemporaryDirectory(prefix="warm-",dir=root)as warm:
        tmp=Path(warm)
        for suffix,src in [("fplus","print(3)\n"),("py","print(3)\n"),
                ("go",'package main\nimport "fmt"\nfunc main(){fmt.Println(3)}\n')]:
            (tmp/("w."+suffix)).write_text(src)
        for name,cmd,build,run in [
            ("fpp",[FPP,"--version"],[FPP,"build",tmp/"w.fplus","--debug","-o",tmp/"w-fpp"],[tmp/"w-fpp"]),
            ("python",[sys.executable,"--version"],[],[sys.executable,tmp/"w.py"]),
            ("go",["go","version"],["go","build","-o",tmp/"w-go",tmp/"w.go"],[tmp/"w-go"])]:
            versions[name]=sp.check_output(cmd,text=True,env=environment()).strip()
            if build:sp.run(build,env=environment(),check=True)
            assert sp.check_output(run,text=True,env=environment()).strip()=="3"
    meta=dict(versions=versions,controller=sources(),cases=digest(root/"cases.json"),
              order=digest(root/"order.json"),fpp_driver=digest(FPP.parent/"compiler/fxx/fpp"))
    x=event(root,"setup",**meta)
    print("ready",len(case_list),"cases",len(schedule()),"programs",x["checksum"])


def load(root):
    events=read(root)
    setup=events[0]
    if setup["event"]!="setup" or setup["controller"]!=sources():
        raise ValueError("protocol changed")
    if setup["fpp_driver"]!=digest(FPP.parent/"compiler/fxx/fpp"):
        raise ValueError("launcher changed")
    if setup["cases"]!=digest(root/"cases.json")or setup["order"]!=digest(root/"order.json"):
        raise ValueError("judge or order changed")
    cases=json.loads((root/"cases.json").read_text())
    order=json.loads((root/"order.json").read_text())
    done=[r for r in events if r["event"]=="attempt" and r["passed"]]
    if len(done)>len(order):raise ValueError("too many attempts marked complete")
    for i,row in enumerate(done):
        if row["number"]!=i+1:raise ValueError("out of order")
    return events,cases,order,len(done)


def current(root,mode):
    events,cases,order,n=load(root)
    if n==len(order):
        print("complete",n)
        return
    item=order[n]
    task=item["task"]
    language=item["language"]
    number=n+1
    suffix=LANGUAGES[language]
    already=[e for e in events if e.get("number")==number]
    if mode in ("start","state"):
        if already and mode=="start":raise ValueError("timer is already running")
        if mode=="start":
            event(root,"start",monotonic_ns=time.monotonic_ns(),**item)
        print(item,flush=True)
        print(next(r for r in TASKS if r["id"]==task),flush=True)
        print("active"if already or mode=="start"else "pending")
        return
    if mode!="submit" or not already or already[0]["event"]!="start":raise ValueError("start first")
    source=sys.stdin.buffer.read()
    if not source.strip():raise ValueError("empty submission")
    attempt=len(already)
    key=f"{number:02}-{task}-{language}-{attempt:02}"
    path=root/"drafts"/(key+"."+suffix)
    with path.open("xb")as f:f.write(source)
    began=already[0]["monotonic_ns"]
    submitted=time.monotonic_ns()
    for record in cases:
        if record["task"]==task and record["phase"]=="development":
            if digest(root/"cases"/task/"development"/(str(record["case"])+".txt"))!=record["sha256"]:
                raise ValueError("judge input changed")
    result,err=evaluate(task,language,path,root/"tries"/key,root/"cases",cases,"development")
    ended=time.monotonic_ns()
    if ended<=began:raise ValueError("monotonic clock moved back")
    event(root,"attempt",attempt=attempt,source_sha256=sha(source),draft=path.name,submitted_ns=submitted,
          elapsed_ns=ended-began,monotonic_ns=ended,**item,**result)
    if result["passed"]:
        accepted=root/"accepted"/task
        accepted.mkdir(exist_ok=True)
        shutil.copyfile(path,accepted/("main."+suffix))
        print("PASS",task,language,"attempt",attempt,"s",round((ended-began)/1e9,3),"accepted",number,"of",len(order))
    else:
        print("REVISE",task,language,"attempt",attempt,result,err)
        raise SystemExit(1)


def main():
    if len(sys.argv)!=3:raise SystemExit("usage: study.py prepare|state|start|submit FOLDER")
    mode=sys.argv[1]
    root=Path(sys.argv[2]).resolve()
    if mode=="prepare":prepare(root)
    elif mode in ("state","start","submit"):current(root,mode)
    else:raise SystemExit("unknown operation")


if __name__=="__main__":
    main()
