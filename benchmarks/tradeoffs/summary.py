"""Audit measurements, recompute paired medians and find non-dominated points."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import median

from programs import ABSTRACTION, OBSERVATION, SPECIALIZATION, affine, versions
from run import numbers

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "benchmarks/results"
OUR = RESULTS / "tradeoffs"
SYS = ROOT / "compiler/fxx/results/system"


def require(condition, label):
    if not condition:
        raise ValueError(label)


def table(p):
    with p.open(newline="") as f:
        return list(csv.DictReader(f))


def write(p, data):
    with p.open("x", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(data[0]),lineterminator="\n")
        out.writeheader()
        out.writerows(data)


def stats(series):
    v = sorted(map(float,series))
    require(len(v)==10 and all(math.isfinite(x) for x in v), "ten finite observations required")
    return median(v),v[1],v[8],v[0],v[-1]


def audit(folder):
    metadata = dict(line.split("=", 1) for line in (folder / "environment.txt").read_text().splitlines() if "=" in line)
    for name in ("affine.f90","run.py","programs.py","plan.md"):
        source=Path(__file__).with_name(name)
        # Until preview 11 the runner copied the old flat compiler binary.
        # Verify those archived timings against their exact driver source.
        if name=="run.py" and metadata[name]=="bf28ad390414757e411243d8242ccd2250eb4ad11e44279d838fa2cfa5a16fa0":
            source=folder/"run.py.source"
        require(hashlib.sha256(source.read_bytes()).hexdigest()==metadata[name],name)
    require(metadata["condition"]=="paired" and metadata["machine"]=="arm64", "expected M5 data")
    variants = [("affine", b, name) for b in ("cpu","llvm") for name in ABSTRACTION]
    variants += [("versions", b, str(n)) for b in ("cpu","debug") for n in SPECIALIZATION]
    variants += [("observe","cpu",name) for name in OBSERVATION]
    raw = table(folder / "raw.csv")
    require(len(raw)==10*len(variants), "incorrect number of records")
    data = defaultdict(dict)
    slots = set()
    for row in raw:
        group, engine, name = (row[x] for x in ("group","backend","variant"))
        key = (group,engine,name)
        trial = int(row["trial"])
        order = int(row["order"])
        require(key in variants and 1<=trial<=10 and trial not in data[key], key)
        require(1<=order<=len(variants) and (order,trial) not in slots, "execution order")
        slots.add((order,trial))
        n,count,base,first,total = numbers(group,trial)
        require([int(row[k]) for k in ("width","iterations","base")]==[n,count,base],key)
        require([float(row[k]) for k in ("first","total")]==[first,total],key)
        text = (versions(int(name)) if group=="versions" else affine("tensor" if group=="observe" else name)).encode()
        require(hashlib.sha256(text).hexdigest()==row["sha256"] and len(text)==int(row["source_bytes"]),key)
        elapsed=float(row["elapsed_us"])
        require(elapsed>0 and math.isclose(elapsed*1e3/n/count,float(row["ns_per_element"]),rel_tol=1e-12),key)
        if group!="observe":
            require(min(float(row[k]) for k in ("artifact_bytes","cold_ms","hot_ms","compile_peak_bytes"))>0,key)
        if group=="versions":
            require(int(name)==int(row["procedures"]),key)
        if group=="observe" and name in ("memory","profile"):
            require(int(row["trace_hits"])>=count, key)
        row["including_setup_us"]=float(row["setup_us"])+elapsed
        row["standalone_build_ms"]=float(row["provider_ms"])+float(row["cold_ms"])
        data[key][trial]=row
    require(len(data)==len(variants), "missing variants")
    summary = []
    for k in variants:
        group,engine,name=k
        rows = list(data[k].values())
        require(len(rows)==10,k)
        fields=["wall_ms","elapsed_us","ns_per_element","setup_us","including_setup_us","peak_bytes"]
        if group!="observe":
            fields+=["cold_ms","provider_ms","standalone_build_ms","hot_ms","compile_peak_bytes",
                     "artifact_bytes","source_bytes","procedures","nodes"]
        else:
            fields+=["trace_rows","trace_hits","trace_bytes"]
        for field in fields:
            mid,lo,hi,lowest,highest=stats(r[field] for r in rows)
            summary.append(dict(group=group,backend=engine,variant=name,metric=field,
                                median=mid,second=lo,ninth=hi,minimum=lowest,maximum=highest))
    return data, summary


def pairs(data):
    answers=[]
    for (group,backend,name),r in data.items():
        if group=="affine":
            baselines=["indexed","native","materialized","tensor"]
            metrics=["elapsed_us","including_setup_us"]
        elif group=="versions":
            baselines=["1"]
            metrics=["elapsed_us","cold_ms","hot_ms","artifact_bytes"]
        else:
            baselines=["normal"]
            metrics=["elapsed_us","wall_ms"]
        for ref in baselines:
            if ref==name:
                continue
            for metric in metrics:
                reference=data[group,backend,ref]
                ratios=[float(r[i][metric])/float(reference[i][metric]) for i in range(1,11)]
                mid,lo,hi,lowest,highest=stats(ratios)
                speed=stats(1/ratio for ratio in ratios)[0]
                answers.append(dict(group=group,backend=backend,variant=name,reference=ref,metric=metric,
                                    relative_cost=mid,second=lo,ninth=hi,minimum=lowest,maximum=highest,
                                    inverse_ratio_median=speed))
    return sorted(answers,key=lambda r:tuple(r[k] for k in ("group","backend","variant","reference","metric")))


def dominates(a,b):
    if a.keys()!=b.keys():
        raise ValueError("mismatched objectives")
    return all(a[k]<=b[k] for k in b) and any(a[k]<b[k] for k in b)


def front(id_,workload,points):
    require(len(points)>1,(id_,workload))
    result=[]
    for label,ob in sorted(points.items()):
        require(all(math.isfinite(x) and x>=0 for x in ob.values()), (label,ob))
        blocked=sorted(other for other,val in points.items() if dominates(val,ob))
        result.append(dict(pair=id_, workload=workload, variant=label, frontier=int(not blocked),
                           dominated_by="|".join(blocked), minimize=json.dumps(ob,sort_keys=True,separators=(",",":"))))
    require(any(r["frontier"] for r in result), (id_,workload))
    return result


def local_front(summary):
    values=defaultdict(dict)
    for r in summary:
        values[r["group"],r["backend"],r["variant"]][r["metric"]]=r["median"]
    result=[]
    for key,group,fields in (
            ("T02","affine",["including_setup_us","peak_bytes","source_bytes"]),
            ("T03","affine",["elapsed_us","peak_bytes","artifact_bytes"]),
            ("T04","versions",["cold_ms","hot_ms","elapsed_us"]),
            ("T05","versions",["cold_ms","elapsed_us","artifact_bytes"]),
            ("T12","observe",["elapsed_us","wall_ms","trace_bytes"])):
        for engine in sorted({b for g,b,n in values if g==group}):
            points={n:{f:y[f] for f in fields} for (g,b,n),y in values.items() if g==group and b==engine}
            if key=="T02":
                # Count the provider too. Otherwise this would reward hiding
                # implementation text behind a short external declaration.
                points["native"]["source_bytes"]+=Path(__file__).with_name("affine.f90").stat().st_size
            if group=="observe":
                # Preserve three separate observations without giving them arbitrary weights.
                for name,p in points.items():
                    p["missing_graph"]=int(name!="stats")
                    p["missing_line_time"]=int(name not in ("profile","memory"))
                    p["missing_memory"]=int(name!="memory")
            if key=="T03":
                for name,p in points.items():
                    p["uses_unsafe"]=int(name=="native")
            result+=front(key,group+"-"+engine,points)
    for key,fields in [("T04",["cold_ms","hot_ms","elapsed_us"]),("T05",["cold_ms","elapsed_us","artifact_bytes"])]:
        points={b+"-"+n:{f:y[f]for f in fields} for (g,b,n),y in values.items() if g=="versions"}
        result+=front(key,"versions-both-builds",points)
    return result

def historical():
    # No ranking of emulator wall times against native hardware.
    results=[]
    groups=defaultdict(dict)
    for r in table(RESULTS/"language/shapes/summary.csv"):
        require(int(r["trials"])==10,r)
        name=r["backend"]+"-"+r["source"]
        groups[r["n"]][name]=dict(time_us=float(r["median_us"]), peak_bytes=int(r["max_rss"]),
                                   binary_bytes=int(r["program_bytes"]),
                                   requires_known_shape=int(r["source"]=="static"))
    for n,points in groups.items():
        results+=front("T01","matrix-"+n,points)
        specialized={k:dict(time_us=p["time_us"],peak_bytes=p["peak_bytes"],binary_bytes=p["binary_bytes"],
                            requires_sme=int(k.startswith("sme-"))) for k,p in points.items() if k.endswith("-static")}
        results+=front("T08","matrix-"+n,specialized)
    records=defaultdict(dict)
    for r in table(RESULTS/"language/builds/summary.csv"):
        if r["mode"]!="check":
            records[r["mode"]][r["stage"]]=float(r["median_ms"])
    results+=front("T04","first-and-warm",
                   {k:dict(miss_ms=r["miss"],hit_ms=r["hit"],first_run_ms=r["run"],repeat_ms=r["run_repeat"])
                    for k,r in records.items()})
    alloc=defaultdict(dict)
    for r in table(SYS/"allocation/summary.csv"):
        obj=alloc[r["backend"]+"-"+r["policy"]]
        field=r["metric"]
        if field in ("p99_ns","p999_ns","allocations","pool_bytes","peak_rss_bytes"):
            obj[field]=float(r["median"])
        if field=="max_ns":
            obj["worst_pause_ns"]=float(r["worst"])
    results+=front("T06","10000-requests",alloc)
    for batch in ("release-a","release-b"):
        groups=defaultdict(dict)
        for r in table(RESULTS/"service"/batch/"summary.csv"):
            require(int(r["n"])==10 and float(r["rps"])>0, r)
            groups[batch+"-"+r["case"]+"-"+r["clients"]][r["method"]]=dict(
                inverse_rps_us=1e6/float(r["rps"]),p99_us=float(r["p99_us"]),
                failures=int(r["failures"]),rss_mib=float(r["rss_mib"]))
        for key,points in groups.items():
            results+=front("T07",key,points)
    # FP32 reference changes after 2048. Do not treat a match with
    # Accelerate at large dimensions as an ordered reference match.
    errors=defaultdict(list)
    for r in table(RESULTS/"matrix/error.csv"):
        errors[r["order"],r["method"]].append(r)
    groups=defaultdict(dict)
    for r in table(RESULTS/"matrix/paired.csv"):
        er=errors[r["order"],r["method"]]
        require(len(er)==2 and {a["data"] for a in er}=={"1","2"},r)
        ref="ordered" if int(r["order"])<=2048 else "accelerate"
        require({x["fp32_reference"] for x in er}==({"1"} if ref=="ordered" else {"6"}),er)
        groups[ref+"-"+r["order"]][r["method"]]=dict(
            median_us=float(r["median_us"]),fp32_bit_mismatches=sum(int(x["bit_mismatches"])for x in er),
            max_normalized=max(float(x["max_normalized"])for x in er))
    for key,points in groups.items():
        results+=front("T09",key,points)
    power=RESULTS/"ai/heterogeneous/independent"
    windows=table(power/"power/windows.csv")
    parameters={row["method"]:row for row in table(power/"summary.csv")}
    energy=json.loads((power/"power/energy.json").read_text())
    require(energy["split"]==[0,7952,2048] and energy["pairs"]==10,energy)
    points={}
    for name in ("metal","mixed"):
        entries=[r for r in windows if r["variant"]==name]
        job=parameters["metal" if name=="metal" else "offload"]
        require(len(entries)==10 and int(job["differences"])==0, job)
        gpu,core=(10000,0) if name=="metal" else (7952,2048)
        # Same explicit-copy model as examples/heterogeneous/policy.fplus.
        moved=gpu*10*4+core*(784+10)*4
        points[name]=dict(estimated_system_uj_per_image=median(float(r["system_uj_image"])for r in entries),
                          late_fraction=sum(int(r["late"])for r in entries)/sum(int(r["sweeps"])for r in entries),
                          explicit_copy_bytes_per_batch=moved,
                          unthrottled_us_separate_run=float(job["batch_us"]))
    results+=front("T10","classification-10000",points)
    old=table(OUR/"legacy.csv")
    points={}
    for mode in ("1.3","unchanged","preserve"):
        cases=[r for r in old if r["mode"]==mode]
        require(len(cases)==16 and len({r["source"] for r in cases})==16,mode)
        points[mode]=dict(changed_files=sum(int(r["edited"]) for r in cases),
                          mismatch_runs=sum(int(r["trials"])-int(r["exact_stdout_and_csv"])for r in cases),
                          median_bytes=median(int(r["executable_bytes"])for r in cases))
    results+=front("T11","16-legacy-programs",points)
    return results


def compute(measured, output):
    data,summary=audit(measured)
    paired=pairs(data)
    all_points=local_front(summary)+historical()
    require({row["pair"] for row in all_points}=={f"T{i:02}" for i in range(1,13)},"missing panel")
    require(len({(r["pair"],r["workload"],r["variant"]) for r in all_points})==len(all_points),"duplicate point")
    output.mkdir(parents=True,exist_ok=False)
    write(output/"medians.csv",summary)
    write(output/"pairs.csv",paired)
    write(output/"frontiers.csv",sorted(all_points,key=lambda r:(r["pair"],r["workload"],r["variant"])))
    panels=len({(r["pair"],r["workload"])for r in all_points})
    print("PASS",len(data)*10,"fresh trials,",panels,"panels,",len(all_points),"points,",
          sum(r["frontier"] for r in all_points),"non-dominated, 12 pairs")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurements",type=Path)
    parser.add_argument("out",type=Path)
    a=parser.parse_args()
    compute(a.measurements,a.out)
