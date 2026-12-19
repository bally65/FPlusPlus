"""Verify the released evidence tables without network access or rebuilding models."""
import csv
import contextlib
import io
import runpy
import hashlib
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
import statistics
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

ROOT=Path(__file__).resolve().parents[2]
RESULTS=ROOT/"compiler/fxx/results"
QA=RESULTS/"quality"
DOC=ROOT/"docs"


def require(condition,message):
    if not condition:
        raise ValueError(message)


def same_bytes(a,b):
    require(a.read_bytes()==b.read_bytes(),"different contents: "+a.name)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path,sep=","):
    with path.open(newline="")as f:
        return list(csv.DictReader(f,delimiter=sep))


def local(source,target):
    link=urlsplit(target)
    if not link.path or link.netloc or link.scheme:
        return 0
    path=(source.parent/unquote(link.path)).resolve()
    require(path.is_relative_to(ROOT) and path.exists(),(str(source.relative_to(ROOT)),target))
    return 1


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items={}
        self.local=0

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="details" and "data-status" in a:
            require(a["id"] not in self.items,a["id"])
            self.items[a["id"]]=a["data-status"]
        if tag=="a":
            self.local+=local(DOC/"checklist.html",a["href"])


def report():
    records=rows(DOC/"acceptance.tsv","\t")
    expected={f"{area}{j:02}" for area,count in zip("LSAEBV",(10,10,6,4,10,8))
              for j in range(1,count+1)}
    require(len(records)==48 and {r["代碼"]for r in records}==expected,"duplicate or missing criterion")
    detail=(DOC/"FPlusPlus_General_Language_Review.md").read_text()
    parsed=Links()
    parsed.feed((DOC/"checklist.html").read_text())
    require(set(parsed.items)==expected,"dashboard keys do not match")
    legend={"局部達標":"ok","部分完成":"part","未達標":"miss","未驗收":"open"}
    for item in records:
        key=item["代碼"]
        text=item["本機證據與缺口"]
        status=item["目前狀態"]
        target=item["範例或測試"]
        require(text and item["原評估或門檻"],key)
        require(parsed.items[key]==legend[status],key)
        require(target!="—" and (ROOT/target).is_file() and (ROOT/target).resolve().is_relative_to(ROOT),key)
        token=f'| [{key} {item["項目"]}](../{target}) | {status} | {text} |'
        require(detail.count(token)==1,("MD or TSV drift",key))
    count=0
    for path in ROOT.rglob("*.md"):
        if any(p in ("target","build",".git","__pycache__",".code-review-graph") for p in path.relative_to(ROOT).parts):
            continue
        # Check local paths only. Network resources and anchors are separate.
        raw=re.sub(r"(?ms)^ *```.*?^ *```[ \t]*$|`[^`\n]+`","",path.read_text())
        for target in re.findall(r"\]\(([^)]+)\)",raw):
            count+=local(path,target)
    print("PASS 48 unique criteria, status and evidence links,",parsed.local,
          "dashboard links,",count,"local Markdown targets")


def quality():
    actual=(RESULTS/"v14/acceptance.log").read_text().splitlines()
    names=set(re.findall(r"^\s*suite (\w+) ",(ROOT/"test.sh").read_text(),re.M))
    require(set(actual[:-1])=={"PASS "+name for name in names} and len(actual)==len(names)+1,"suite set")
    require(actual[-1]==f"{len(names)} passed, 0 failed","core failure")
    steps="boundary scopes cache core manuals differential generated coverage literals numerical release sanitizers".split()
    require((QA/"ci.log").read_text().splitlines()==["PASS "+s for s in steps],"CI status")
    for arch in ("x86_64","aarch64"):
        for osname in ("windows","linux"):
            text=(RESULTS/f"platform/seed-{osname}-{arch}.log").read_text()
            require(text.rstrip().endswith("SUITE_EXIT=0"),"guest status")
            require("statistics" in text and "PASS" in text,"missing self-hosted application")
    require("PASS standalone compiler" in (RESULTS/"platform/seed-intel.log").read_text(),"Intel session")
    evidence=(RESULTS/"bootstrap/modules.log").read_text()
    for file in ("stage0.f90","scanner.fplus","seed.fplus"):
        require(sha(preview_input("compiler/fxx/tools/bootstrap/"+file))in evidence,("historical seed changed",file))
    require("PASS identical source in 10 bootstrap chains of 3 generations" in evidence,"bootstrap count")
    rules=json.loads((ROOT/"compiler/fxx/tests/quality/policy.json").read_text())
    coverage=json.loads((QA/"coverage/coverage.json").read_text())
    limits=rules["instrumented_frontend"]
    require(coverage["passed"] and coverage["rules"]==limits,"coverage criteria")
    files=rows(QA/"coverage/files.csv")
    for k in ("lines","covered","called","functions","branches","taken"):
        require(coverage[k]==sum(int(x[k]) for x in files),k)
    for label,top,all_key,limit in [("line","covered","lines","executable_line"),
                                    ("function","called","functions","function"),
                                    ("branch","taken","branches","taken_branch")]:
        fraction=100*coverage[top]/coverage[all_key]
        require(math.isclose(fraction,coverage[label+"_percent"]) and fraction>=limits["minimum_"+limit+"_percent"],label)
    for r in rows(QA/"coverage/corpus.csv"):
        if not r["source"].startswith("temporary/"):
            require(sha(preview_input(r["source"]))==r["source_sha256"],r["source"])
    require(len(files)==coverage["source_files"] and len(files)>=limits["minimum_distinct_translation_files"],"files")
    require(coverage["programs"]>=limits["minimum_successful_programs"],"programs")
    grammar=json.loads((QA/"grammar-10k/grammar.json").read_text())
    require(grammar["positive"]==grammar["negative"]==rules["grammar"]["full_seed_count"],"seeds")
    trial=rows(QA/"grammar-10k/properties.csv")
    slots={(int(row["trial"]),row["engine"]) for row in trial if int(row["success"])==1 and int(row["programs"])==32}
    require(slots=={(i,m) for i in range(1,1+rules["grammar"]["full_executable_batches"])
                    for m in ("cpu","llvm","incremental","lto","debug")} and len(slots)==len(trial),"properties")
    print("PASS",len(names),"core suites, CI stages, 5 translated/guest CPU environments, compiler and quality thresholds")


def vision():
    folder=RESULTS/"ai/ptx/vision"
    kit=folder/"kit"
    host=json.loads((kit/"result.json").read_text())
    tests=rows(kit/"trials.csv")
    require(host["gpu_execution"] is False and len(tests)==100 and host["trials"]==10,"kit trials")
    require(sum(int(r["compared_fp32"]) for r in tests)==host["fp32_comparisons"]==7780000,"kit outputs")
    require(all(int(r["different_bits"])==0 and r["all_classes_sha256"]==host["classes_sha256"] for r in tests),
            "kit comparisons")
    fingerprints=[s.split()[-1] for s in (kit/"m5.log").read_text().splitlines()
                  if s.startswith("PASS 24 matching PTX files")]
    require(len(fingerprints)==2 and len(set(fingerprints))==1 and len(fingerprints[0])==64,"kit SHA-256")
    for arch in ("x86_64","aarch64"):
        text=(kit/f"linux-{arch}.log").read_text()
        require(text.endswith("SUITE_EXIT=0\n") and "PASS 24 PTX files" in text
                and "PASS device path failed without libcuda" in text,arch)
    same_bytes(folder/"cubin1.log",folder/"cubin2.log")
    files={s.split()[1]for s in (folder/"modules.sha256").read_text().splitlines()}
    builds=[s.split()for s in (folder/"cubin1.log").read_text().splitlines()]
    require(len(files)==len(builds)==88 and files=={x[1]for x in builds if x[0]=="ASSEMBLED" and int(x[2])>0},"PTX assembly")
    meta=json.loads((folder/"mnist/result.json").read_text())
    require(meta["gpu_execution"] is False and meta["trials"]==10 and meta["bit_mismatches"]==0,"host-only result")
    for name,part in meta["kernels"].items():
        require(part["source"]==sha(ROOT/f"examples/cuda/vision/{name}.fplus"),"layer mismatch")
    runs=rows(folder/"mnist/trials.csv")
    allowed={32,48,64,96,128,160,192,224,256,512}
    require(len(runs)==100 and len({(r["run"],r["group"])for r in runs})==100,"repeated trial")
    for i in range(1,11):
        require({int(r["threads"])for r in runs if int(r["group"])==i}==allowed,"block sizes")
        require(sum(int(r["correct_labels"])for r in runs if int(r["run"])==i)==meta["correct"],"label count")
    require(all(int(r["different_bits"])==0 and int(r["images"])==1000 for r in runs),"FP32 difference")
    require(sum(int(r["compared_fp32"]) for r in runs)==meta["fp32_comparisons"]==77800000,"comparison count")
    measured=rows(ROOT/"benchmarks/results/ai/heterogeneous/wide/trace/runs.csv")
    require({r["all_classes_sha256"] for r in runs}=={r["labels_sha256"] for r in measured}=={meta["classes_sha256"]},
            "class mismatch")
    print("PASS 88 cross-assembled modules, 77,800,000 FP32 comparisons using host IR and M5 label agreement")



def science():
    result=ROOT/"benchmarks/results/scientific"
    def outputs(name):
        data=rows(result/name/"raw.csv")
        require(len(data)==580 and all(r["verified"]=="1" for r in data),"scientific observations")
        return {(r["trial"],r["engine"],r["case"],r["method"]):(r["count"],r["sha256"]) for r in data
                if r["engine"] in ("cpu","llvm")}
    require(outputs("preview11")==outputs("replay11"),"numerical output changed on replay")
    require(outputs("series2")==outputs("replay12"),"repeat of previous tensor and solver inputs")
    for folder in ("preview11","series1","series2","series12"):
        d=result/folder
        origin=json.loads((d/"environment.json").read_text())
        for file,expected in origin["sources"].items():
            actual="driver_full.fplus" if folder=="preview11" and file=="driver.fplus" else file
            require(sha(ROOT/"benchmarks/scientific"/actual)==expected,(folder,file))
        require(origin["repeat"]==96,"unexpected trial duration")
        with TemporaryDirectory() as temp:
            path=Path(temp)
            for file in d.glob("*"):
                if file.suffix in (".json",".csv"):
                    (path/file.name).write_bytes(file.read_bytes())
            child([ROOT/"benchmarks/scientific/summary.py",path])
            same_bytes(path/"verification.json",d/"verification.json")
        entries=rows(ROOT/"benchmarks/results/language"/folder/"strongest.csv")
        require(len(entries)==10 and entries[-1]["case"]=="geomean","native workload count")
        with TemporaryDirectory() as work:
            path=Path(work)
            original=ROOT/"benchmarks/results/language"/folder
            (path/"raw.csv").write_bytes((original/"raw.csv").read_bytes())
            child([ROOT/"benchmarks/language/summarize.fplus",path])
            for file in ("comparison.csv","strongest.csv","rust.csv","measurements.csv"):
                same_bytes(path/file,original/file)
    print("PASS native and scientific tables in four experiments, identical outputs on both replays")


def registry():
    folder=ROOT/"benchmarks/results/scale/registry11"
    old=ROOT/"benchmarks/results/scale/official/domain"
    first=rows(old/"trials.csv")
    trials=rows(folder/"trials.csv")
    require(len(first)==len(trials)==10,"number of input sets")
    for a,b in zip(first,trials,strict=True):
        require(a["fpp_sha"]==a["cpp_sha"]==b["cpp_sha"]==b["fpp_sha"],"inconsistent scientific archive")
        require(a["seed"]==b["seed"] and int(b["functions"])==2115,"different package input")
        require(int(b["bit_exact"])==int(b["values"])==28444,"nonidentical F++ package result")
    coverage=rows(folder/"coverage.csv")
    require(len(coverage)==len({x["id"] for x in coverage})==2115,"missing helper")
    require(all(int(x["fully_finite"])==10 and int(x["exact"])==int(x["values"])for x in coverage),
            "nonfinite package data")
    require(sum(int(x["values"]) for x in coverage)==284440,"missing values")
    logs=(folder/"offline.log").read_text()
    lock=(ROOT/"examples/libxc_package/registry.lock").read_text()
    require(all(line.split()[-1] in logs for line in lock.splitlines() if line.startswith("use ")), "lock changed")
    require("FPP1404" in (folder/"boundary.log").read_text(), "missing native policy test")
    require("PASS registry install" in (folder/"distribution.log").read_text(), "missing clean rebuild")
    print("PASS two offline packets, 2,115 helpers and 284,440 finite FP64 matches")


def child(args):
    if args[0].suffix==".fplus":
        command=[ROOT/"fpp","run",args[0],"--std=m1","--cpu","--deny-unsafe","--cache","--",*args[1:]]
    else:
        command=[sys.executable,"-B",*args]
    p=sp.run(command,cwd=ROOT,capture_output=True,text=True,timeout=180)
    require(p.returncode==0,(args[0].name,p.stderr[-800:]))


def stress():
    template=(ROOT/"compiler/fxx/tests/system/soak.fplus").read_bytes()
    results=RESULTS/"system"
    modes=[("hour","cpu",3600,40),("repeat11/cpu","cpu",600,4),("repeat11/llvm","llvm",600,4)]
    total=0
    for path,mode,seconds,pause in modes:
        folder=results/path
        summary=(folder/"summary.log").read_text().splitlines()
        status,jobs,allocations,hits,peak,duration=summary[0].split()
        jobs=int(jobs)
        require(status=="soak-pass" and jobs>0 and jobs%128==0 and
                jobs==int(allocations)+int(hits) and min(int(allocations),int(peak),int(hits))>0,path)
        require(seconds*10**9<=int(duration)<(seconds+90)*10**9,"soak duration")
        if path!="hour":
            actual=template.replace(b"assert t.delay(40).ok",f"assert t.delay({pause}).ok".encode())
            require(summary[1]==f"mode={mode} seconds={seconds} idle_ms={pause} burst=128 workers=4",mode)
            require(summary[2]=="workload_sha256="+hashlib.sha256(actual).hexdigest(),"soak source")
        records=rows(folder/"rss.csv")
        stamps=[float(r["seconds"])for r in records]
        require(stamps[0]<1 and seconds-10<stamps[-1]<seconds+5 and
                all(0<b-a<10 for a,b in zip(stamps,stamps[1:])),path)
        rss=[int(r["rss_kib"])for r in records if float(r["seconds"])>=1 and int(r["rss_kib"])>0]
        require(len(rss)>=seconds//6,"RSS samples")
        text=(f"RSS KiB min {min(rss)}, max {max(rss)}, medians of first/last 12 samples "
              f"{statistics.median(rss[:12])}/{statistics.median(rss[-12:])}")
        require(summary[-1]==text,"RSS summary")
        total+=jobs
    first=rows(results/"stress.csv")
    recent=rows(results/"repeat11/stress.csv")
    require(len(first)==len(recent)==2560,"thread trial count")
    expected={(mode,k)for mode in ("debug","cpu","llvm","incremental","lto")for k in range(1,513)}
    for a,b in zip(first,recent,strict=True):
        expected.remove((b["mode"],int(b["run"])))
        require(all(a[k]==b[k] for k in ("mode","run","workers","messages","result")) and
                b["result"]=="1" and float(b["wall_ms"])>0,"thread trial")
    require(not expected and sum(int(r["messages"])for r in recent)==14748000,"thread jobs")
    print("PASS 2,560 short processes and 14,748,000 channel messages on replay")
    print("PASS three stress runs,",total,"jobs, including independent GNU and LLVM counters and RSS")


def source_hosts():
    for arch in ("aarch64","x86_64"):
        for prefix in ("source","ci"):
            log=(RESULTS/f"platform/{prefix}-windows-{arch}.log").read_text()
            require("Guest "+arch in log and "wine-11.21" in log and log.endswith("SUITE_EXIT=0\n"),arch)
            require("PASS built F++ CPU launcher and compiler locally" in log and
                    all("Building "+s in log for s in ("tree","parser","lower","llvm","main")),arch)
            require(all(log.count(name)==10 for name in ("path-ok","axis-pass","lanes-pass")),arch)
            if prefix=="source":
                require(log.count("PASS Windows translation ")==9 and
                        "PASS existing host directory rejected" in log and
                        "PASS source build followed by Windows CPU and self-hosted compiler tests" in log,arch)
            else:
                require(log.count("PASS compiled ")==10 and "PASS self-hosted compiler comparison" in log,arch)
                require("PASS UTF-8 names" in log and "PASS raw UTF-8 byte checks" in log,arch)
                require([int(v)for v in re.findall(r"exact id +([0-9]+)",log)]==
                        [2**53+i for i in (1,4,7)],"exact Windows identifiers")
    manuals=(QA/"manuals.log").read_text()
    require(manuals.count("eight corruptions rejected")==2,"observation controls")
    tests=(QA/"release.log").read_text()
    require("PASS SPDX 2.3 JSON schema" in tests and tests.count("PASS rejected ")==13,"package controls")
    print("PASS Windows PE source builds under Wine, UTF-8, signed i64 and release controls")



def ai(temp):
    raw=ROOT/"benchmarks/results/ai"
    examples=ROOT/"examples"
    for name,tables in (("qwen",("cases.csv","summary.csv")),("vision",("pairs.csv","summary.csv"))):
        work=temp/name
        work.mkdir()
        for fname in ("config.json","measurements.jsonl"):
            (work/fname).write_bytes((raw/name/fname).read_bytes())
        child([examples/name/"summarize.py",work])
        for table in tables:
            same_bytes(work/table,raw/name/table)
    q={r["method"]:r for r in rows(raw/"qwen/summary.csv")}
    require(q["bf16"]["thresholds"]=="1" and q["bf16"]["exact"]==q["bf16"]["total"]=="180","BF16")
    require(q["native"]["exact"]=="80" and q["native"]["eligible"]=="0","mixed precision divergence")
    v={r["method"]:r for r in rows(raw/"vision/summary.csv")}
    for k in ("cpu","llvm"):
        require(v[k]["b05"]=="1" and v[k]["checkpoints_equal"]=="10" and v[k]["replay_errors"]=="0",k)
    different=sum(int(r["different_classes"]) for r in rows(raw/"vision/pairs.csv") if r["method"]=="pt-fused")
    require(different==228,"independently trained models")
    print("PASS 540 Qwen3 measurements including divergent results, 80 MNIST training trials and paired quality")

    hetero=raw/"heterogeneous"
    code=examples/"heterogeneous"
    processes=0
    for experiment in ("short","sustained","wide","offload","independent"):
        source=hetero/experiment
        target=temp/experiment
        target.mkdir()
        for name in ("configuration.json","measurements.jsonl"):
            (target/name).write_bytes((source/name).read_bytes())
        child([code/"compare.py",target,"--summary-only"])
        for name in ("summary.csv","ratios.csv"):
            same_bytes(source/name,target/name)
        snapshots=[json.loads(x)for x in (target/"measurements.jsonl").read_text().splitlines()]
        processes+=len(snapshots)
        require(all(r["gpu"]+r["core"]+r["cpu"]==10000 and r["runs"]>0 and r["ns"]>0
                    for r in snapshots),experiment)
        if experiment=="independent":
            require(len(snapshots)==70 and len({r["prediction_sha256"]for r in snapshots})==1
                    and all(r["differences"]==0 and r["correct"]==9816 for r in snapshots),experiment)
        if not (source/"power").is_dir():
            continue
        source=source/"power"
        target=target/"power"
        child([code/"energy_report.py",source/"controller.log",target])
        for name in ("windows.csv","energy-pairs.csv"):
            same_bytes(source/name,target/name)
        recorded=json.loads((source/"energy.json").read_text())
        computed=json.loads((target/"energy.json").read_text())
        require(all(computed[k]==value for k,value in recorded.items() if k in computed),"energy calculation")
        require(set(computed)-set(recorded)<=({"split"} if experiment=="wide" else set()),"energy fields")
        ratios=rows(target/"energy-pairs.csv")
        require(len(ratios)==10,"energy pairs")
        over=sum(float(r["system_ratio"])>1.1 for r in ratios)
        if experiment=="independent":
            files=rows(source/"processes.csv")
            require(len(files)==recorded["independent_processes"]==10,"independent trials")
            combined=[]
            for number,r in enumerate(files,1):
                trial=source/f"trial-{number:02}.log"
                require(int(r["trial"])==number and sha(trial)==r["controller_sha256"],trial.name)
                require(r["first"]==("metal" if number%2 else "mixed") and int(r["wall_ns"])>0,"power order")
                lines=trial.read_text().splitlines()
                require(len(lines)==4 and lines[-1].split()==["verified","1"],"power window count")
                require(lines[0].split()==["split","0","7952","2048"],"power split")
                if number==1:
                    combined.append(lines[0])
                combined.extend(lines[1:3])
            require(combined+["verified 10"]==(source/"controller.log").read_text().splitlines(),"controller log")
            require(over==recorded["over_110pct"]==0 and recorded["all_pairs_within_limit"],"energy target")
            require(recorded["interval_within_limit"]==(computed["hi"]<=1.1),"energy interval")
        else:
            require(over>0,"historical misses")
    print("PASS",processes,"placement trials, 30 energy pairs and all independent controller records")


def repeated_models(temp):
    root=ROOT/"benchmarks/results/ai"
    def records(d):
        return [json.loads(s)for s in (d/"measurements.jsonl").read_text().splitlines()]
    for group,table,expected in (("qwen","cases.csv",540),("vision","pairs.csv",80)):
        before=root/group
        actual=root/(group+"12")
        work=temp/(group+"12")
        work.mkdir()
        require(json.loads((actual/"config.json").read_text())==json.loads((before/"config.json").read_text()),
                (group,"model configuration mismatch"))
        for key in ("config.json","measurements.jsonl"):
            (work/key).write_bytes((actual/key).read_bytes())
        child([ROOT/"examples"/group/"summarize.py",work])
        same_bytes(work/table,actual/table)
        same_bytes(work/"summary.csv",actual/"summary.csv")
        new=records(actual)
        old=records(before)
        require(len(new)==len(old)==expected,(group,"wrong trial count"))
        if group=="qwen":
            order=("method","size","trial","case")
            require(all(all(a[k]==b[k]for k in order) and a["prompt"]==b["prompt"]for a,b in zip(old,new,strict=True)),
                    "different model order or tokens")
            shared=sum(a["output"]==b["output"] for a,b in zip(old,new,strict=True))
            methods={r["method"]:r for r in rows(actual/"summary.csv")}
            require(methods["bf16"]["exact"]==methods["bf16"]["total"]=="180" and
                    methods["native"]["eligible"]=="0","check precision contract")
            print("PASS Qwen3 rerun, BF16 outputs match all 180 references,",shared,"of 540 outputs unchanged")
        else:
            same_bytes(actual/"digests.json",before/"digests.json")
            require(all(a["trial"]==b["trial"] and a["method"]==b["method"] for a,b in zip(old,new,strict=True)),
                    "different training order")
            fpp=[(a,b)for a,b in zip(old,new,strict=True) if b["method"] in ("cpu","llvm")]
            require(len(fpp)==20 and all(b["torch_replay_errors"]==0 and b["same_snapshot_as_gnu"]for _,b in fpp),
                    "training checkpoint error")
            shared=sum(a["checkpoint_sha256"]==b["checkpoint_sha256"] for a,b in fpp)
            print("PASS 80 real training runs and checkpoint replay,",shared,"of 20 F++ checkpoints unchanged")
    chart=temp/"measurements.html"
    child([ROOT/"tools/report/measurements.py",chart])
    same_bytes(chart,DOC/"measurements.html")
    page=chart.read_text()
    data=json.loads(page.split("const tests=",1)[1].split(";\nconst get=",1)[0])
    require([g["key"]for g in data]==["B02","B03","B04","B05","B06","B07"],"chart keys")
    expected=[20,12,38,4,18,4]
    total=0
    for wanted,group in zip(expected,data,strict=True):
        require(len(group["panels"])==(4 if group["key"]=="B06" else 2),group["key"])
        for panel in group["panels"]:
            require(local(DOC/"measurements.html",panel["source"])==1,"missing raw data")
            require(sum(len(r["values"])for r in panel["data"])==wanted,"chart values")
            total+=wanted
    print("PASS 14 M5 panels,",total,"summary values and intervals")


def service(temp):
    base=ROOT/"benchmarks/results/service"
    calculate=runpy.run_path(str(ROOT/"benchmarks/service/run.py"))["summarize"]
    for group in ("baseline","queue","queue-repeat","release-a","release-b"):
        source=base/group
        dest=temp/("service-"+group)
        dest.mkdir()
        (dest/"runs.csv").write_bytes((source/"runs.csv").read_bytes())
        trials=rows(dest/"runs.csv")
        keys={(int(r["trial"]),r["method"],r["case"],int(r["Clients"])) for r in trials}
        require(len(keys)==len(trials)==300 and all(int(r["Failures"])==0 and int(r["Requests"])==8192
                                                  for r in trials),group)
        with contextlib.redirect_stdout(io.StringIO()):
            calculate(dest,10)
        same_bytes(dest/"summary.csv",source/"summary.csv")
        if group.startswith("release-"):
            for method,hits in (("fpp",6),("lto",6),("llvm",3)):
                cases=[r for r in rows(dest/"summary.csv")if r["method"]==method]
                require(len(cases)==6 and sum(float(r["paired_rps"])>=.90 and float(r["paired_p99"])<=1.10
                                               for r in cases)==hits,(group,method))
    print("PASS five service tables, 1,500 processes, including negative throughput or P99 results")


def scale():
    base=ROOT/"benchmarks/results/scale/official"
    code=runpy.run_path(str(ROOT/"benchmarks/scale/summarize.py"))
    cfg=json.loads((base/"environment.json").read_text())
    project=json.loads((base/"project.json").read_text())
    require(sha(base/"source.sha256")==cfg["project_hash"] and sha(base/"fpp.lock")==cfg["lock_digest"],"project")
    require(project["executable_source_lines"]["fpp"]==203584 and project["formulas"]>=100000,"project size")
    records=rows(base/"builds.csv")
    data={(r["phase"],r["language"],int(r["trial"])):r for r in records}
    require(len(records)==len(data)==60,"build trials")
    expected={}
    for phase in ("full","unchanged","edit"):
        times={}
        for language,units in (("fpp",114),("cpp",112)):
            trials=[data[phase,language,k]for k in range(1,11)]
            built={"full":units,"unchanged":0,"edit":1}[phase]
            for i,r in enumerate(trials,1):
                require(int(r["jobs"])==cfg["jobs"]==4 and int(r["compiled"])==built and
                        int(r["reused"])==units-built,(phase,language,i))
                require((r["output_sha256"]==data["full",language,i]["output_sha256"])==(phase!="edit"),"rebuild")
                require(float(r["edited_value"])==float(data[phase,"cpp",i]["edited_value"]),"edit result")
                if phase=="edit":
                    require(r["units"]==("part2.o" if language=="fpp" else "unit000.cpp"),"only target module")
            times[language]=[int(r["elapsed_ns"])/1e9 for r in trials]
            expected[phase,language+"_seconds"]=code["interval"](times[language])
            expected[phase,language+"_bytes"]=code["interval"]([int(r["bytes"])for r in trials])
        expected[phase,"fpp_over_cpp_time"]=code["interval"]([a/b for a,b in zip(times["fpp"],times["cpp"],strict=True)])
    for r in rows(base/"summary.csv"):
        values=expected.pop((r["phase"],r["measurement"]))
        require([float(r[k])for k in ("median","order2","order9","minimum","maximum")]==values,"build summary")
    require(not expected,"missing build comparisons")
    print("PASS all 60 build records, cold, warm and one-module rebuild statistics")


def preview_input(relative):
    # Bind every archived byte to its original recorded hash. Live sources
    # and replays for the experimental branch have a separate manifest.
    old=ROOT/"benchmarks/results/preview12"/(relative+".source")
    return old if old.is_file() else ROOT/relative


def reproducible():
    folder=QA/"reproducible"
    portable=rows(folder/"portable.csv")
    require(len(portable)==3 and all(r["identical"]=="1" and r["sha256_1"]==r["sha256_2"] for r in portable),
            "portable pair")
    for name,expected in (("intermediate-pairs",9),("first-success",10)):
        history=rows(folder/(name+".csv"))
        require(len(history)==10 and sum(r["sha256_1"]==r["sha256_2"] for r in history)==expected,name)
    for name,n,variants in (("observations-original",10,2),("observations-contiguous",12,1),
                            ("science-first",5,2),("science-flag",5,2),("science-contiguous",12,1)):
        records=rows(folder/(name+".csv"))
        for product in ("full.o","app" if name.startswith("science")else "prog"):
            group=[item for item in records if item["phase"]==product]
            require(len(group)==n and {int(r["trial"])for r in group}==set(range(1,n+1)) and
                    len({item["sha256"]for item in group})==variants,(name,product))
    log=rows(folder/"trials.csv")
    config=json.loads((folder/"setup.json").read_text())
    require(len(log)==100 and config["pairs"]==10,"independent builds")
    for fname,expected in config["source"].items():
        require(sha(preview_input(fname))==expected,("rebuild inputs",fname))
    require(len(config["libraries"])==4,"reference libraries")
    names={"observations-cpu","observations-llvm","science-cpu","science-llvm","train-cpu","train-llvm",
           "classify","power","qwen","qwen-bf16"}
    require({r["program"]for r in log}==names,"application set")
    for name in sorted(names):
        series=[r for r in log if r["program"]==name]
        require(len(series)==10 and {int(r["trial"])for r in series}==set(range(1,11)),name)
        require(len({r["sha256_1"]for r in series})==1 and all(
            r["identical"]=="1" and r["sha256_1"]==r["sha256_2"] and
            int(r["bytes_1"])==int(r["bytes_2"])>0 for r in series),name)
    trans=rows(ROOT/"benchmarks/results/language/startup12/translation.csv")
    require(len(trans)==18 and len({(r["kernel"],r["format"])for r in trans})==18,"kernel count")
    for r in trans:
        require(sha(ROOT/r["source"])==r["input_sha256"] and r["prior_sha256"]==r["current_sha256"]
                and int(r["same"])==1,"kernel comparison")
    inputs=json.loads((QA/"model-inputs.json").read_text())
    require(set(inputs["executables"])=={"train-cpu","train-llvm","qwen","qwen-bf16","power","classify"},
            "model application set")
    for filename,expected in inputs["sources"].items():
        require(sha(preview_input(filename))==expected,("model source changed",filename))
    for row in log:
        if row["program"]in inputs["executables"]:
            require(inputs["executables"][row["program"]]==row["sha256_1"],"different model build")
    print("PASS",len(inputs["sources"]),"model inputs and six executable hashes")
    print("PASS compiler variation controls, 200 applications across 20 roots and 18 numerical kernel artifacts")


def cache_results():
    # Immutable 1.4 measurement input from 1a59f2197210691ce689554ce4e6864a8e873607.
    # M1's executable driver is independently covered by the current source manifest.
    preview_driver=preview_input("compiler/fxx/fpp")
    require(sha(preview_driver)=="cc81327da8eca78f332f494b3d288ae6553ee8cb0452a5b2f7646d52bb3ad612",
            "preview driver snapshot")
    updates=QA/"upgrade"
    issue=(updates/"preview11-shared.log").read_text()
    require("struct JsonDoc" in issue and "modules contain only imports and def" in issue,"original failure")
    for label in ("preview11-standard","preview12-shared","preview12-standard"):
        record=(updates/(label+".log")).read_text()
        require("1.3.0" in record and "1.4.0-dev" in record and
                "PASS backup still runs" in record and "PASS same project output" in record,label)
    tests=(updates/"checks.log").read_text()
    require(all(v in tests for v in ("ten concurrent cold requests","ten concurrent repair requests",
                "32 alternating checks","14 units","five rejected internal module records",
                "cached syntax","compiler, REPL, package resolver and language server")),"missing cache tests")
    for r in rows(QA/"coverage/clients.csv"):
        require(sha(preview_input("compiler/fxx/tests/"+r["client"]))==r["sha256"] and int(r["passed"])>0,r["client"])
    for name in ("intel","linux-aarch64","linux-x86_64"):
        record=(RESULTS/"platform"/("cache-"+name+".log")).read_text()
        require("PASS verified tool directory" in record and "standalone compiler" in record,name)
        if name.startswith("linux"):
            require(record.endswith("SUITE_EXIT=0\n"),name)
    print("PASS upgrade and backup controls, compiler cache invalidation and repeated platform tests")
    bench=ROOT/"benchmarks"
    for directory,program,folder,entry in (
            ("scale","batch.py","paired12","summary"),("language","host_cache.py","startup12","summarize")):
        base=bench/"results"/directory/folder
        info=json.loads((base/"setup.json").read_text())
        if directory=="scale":
            require(info["trials"]==10 and info["flags"]==["--locked","--offline","--incremental","--jobs","4","--stats"],
                    "module comparison settings")
            for relative,digest in info["tool_inputs"].items():
                require(sha(preview_input(relative))==digest,relative)
            initial=json.loads((base/"initial.json").read_text())
            require(initial["compiled"]==114 and initial["text_sha"]==info["reference_sha"] and
                    initial["fp64"]==initial["reference"] and initial["affected_values"]==0,"reference program")
            old=base/"initial-attempt"
            former=json.loads((old/"setup.json").read_text())
            require(sha(old/"batch.py.source")==former["tool_inputs"]["benchmarks/scale/batch.py"] and
                    "ValueError: unrelated formula changed" in (old/"failure.log").read_text(),"earlier attempt")
            latest=rows(base/"trials.csv")
            require(len(latest)==40 and len({r["source_sha"] for r in latest})==11,"recorded edits")
            for row in latest:
                edit=row["phase"]=="edit"
                require(int(row["affected_values"])==(5254 if edit else 0) and
                        int(row["affected_functions"])==(162 if edit else 0),"reference dependencies")
                if not edit:
                    require(row["reference"]==initial["reference"] and row["object_sha"]==initial["object_sha"],
                            "unchanged program")
        else:
            require(info["source"]==sha(bench/directory/program) and info["count"]==30,"launch comparison")
            require(info["drivers"]["current"]==sha(preview_driver),"preview compiler driver")
        sys.path.insert(0,str(bench/directory))
        try:
            calculate=runpy.run_path(str(bench/directory/program))[entry]
            calculated=calculate(base)
        finally:
            sys.path.pop(0)
        with (base/"summary.csv").open() as file:
            measured=list(csv.reader(file))[1:]
        require(measured==[[str(v) for v in row]for row in calculated],(directory,"benchmark drift"))
    print("PASS 150 CLI starts, 40 module builds and 1,137,760 C++ FP64 matches")


def derived(temp):
    base=ROOT/"benchmarks"
    path=base/"results/tradeoffs"
    child([base/"development/combine.py",temp/"combined.csv"])
    same_bytes(base/"development/combined.csv",temp/"combined.csv")
    child([base/"tradeoffs/summary.py",path/"official",temp/"tables"])
    for name in ["frontiers","medians","pairs"]:
        same_bytes(path/("analysis/"+name+".csv"),temp/("tables/"+name+".csv"))
    child([base/"tradeoffs/explorer.py",temp/"tables/frontiers.csv",temp/"chart.html"])
    same_bytes(path/"explorer.html",temp/"chart.html")
    timeline=ROOT/"examples/heterogeneous"
    archive=base/"results/ai/heterogeneous"
    for d in (archive/"trace",archive/"wide/trace"):
        child([timeline/"cpu_samples.py",d])
        child([timeline/"timeline.py",d,temp/"chart.html"])
        same_bytes(temp/"chart.html",d/"index.html")
    print("PASS development task hashes, Pareto tables, CPU overlap and three offline views")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Please run with Python assertions enabled")
    report()
    quality()
    stress()
    source_hosts()
    vision()
    registry()
    science()
    scale()
    cache_results()
    reproducible()
    with TemporaryDirectory(prefix="Fpp evidence ")as directory:
        ai(Path(directory))
        repeated_models(Path(directory))
        service(Path(directory))
        derived(Path(directory))
    sp.run([sys.executable,"-B",ROOT/"ci/verify_cloud.py"],check=True)
    sp.run([sys.executable,"-B",ROOT/"benchmarks/rounding/verify.py"],check=True)
    sp.run([sys.executable,"-B",ROOT/"benchmarks/matrix_i32/report.py"],check=True,stdout=sp.DEVNULL)
    print("PASS 200 shared-host matrix measurements and all paired columns")
    print("PASS offline evidence checks")
