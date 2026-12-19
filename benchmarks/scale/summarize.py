"""Validate every build and attach paired intervals without discarding outliers."""
from collections import defaultdict
from pathlib import Path
from statistics import median
import argparse
import csv
import hashlib
import json
import math
import shutil


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def interval(samples):
    values=sorted(samples)
    if len(values)!=10 or any(not math.isfinite(x) for x in values):
        raise ValueError("ten finite trials required")
    return [median(values),values[1],values[-2],values[0],values[-1]]


def summarize(project,work,dest):
    with (work/"builds.csv").open()as file:
        rows=list(csv.DictReader(file))
    metadata=json.loads((work/"environment.json").read_text())
    source=json.loads((project/"project.json").read_text())
    if digest(project/"source.sha256")!=metadata["project_hash"] or source["formulas"]<100000:
        raise ValueError("source identity or formula count")
    if digest(work/"fpp/fpp.lock")!=metadata["lock_digest"]:
        raise ValueError("lockfile identity")
    if len(rows)!=60:
        raise ValueError("expected 2 languages × 3 phases × 10 repetitions")
    buckets=defaultdict(list)
    for i,row in enumerate(rows):
        trial=i//6+1
        phase=("full","unchanged","edit")[(i%6)//2]
        language="fpp" if (trial+i)%2 else "cpp"
        if (row["phase"],row["language"],int(row["trial"]))!=(phase,language,trial):
            raise ValueError(("unexpected order",i))
        if int(row["jobs"])!=metadata["jobs"]:
            raise ValueError("parallelism changed")
        expected=source["modules"]+(3 if language=="fpp" else 1)
        built=dict(full=expected,unchanged=0,edit=1)[phase]
        if (int(row["compiled"]),int(row["reused"]))!=(built,expected-built):
            raise ValueError((i,"unexpected unit count"))
        if phase=="edit":
            filename={"fpp":"part2.o","cpp":"unit000.cpp"}[language]
            if row["units"]!=filename:raise ValueError("unexpected invalidation")
        if min(int(row["bytes"]),int(row["elapsed_ns"]))<=0:
            raise ValueError("invalid sample")
        buckets[phase,language].append(row)
    fields=["phase","measurement","median","order2","order9","minimum","maximum"]
    output=[]
    for phase in ("full","unchanged","edit"):
        times={}
        for language in ("fpp","cpp"):
            samples=buckets[phase,language]
            baseline=buckets["full",language]
            times[language]=[int(r["elapsed_ns"])/1.e9 for r in samples]
            for i,(sample,base) in enumerate(zip(samples,baseline),1):
                matches=sample["output_sha256"]==base["output_sha256"]
                if matches!=(phase!="edit"):
                    raise ValueError(("unexpected binary comparison",phase,language,i))
                delta=i*.125 if phase=="edit" else 0.
                alternate=buckets[phase,"cpp" if language=="fpp"else "fpp"][i-1]
                expected=float(base["edited_value"])+delta
                value=float(sample["edited_value"])
                if not math.isfinite(value) or abs(value-expected)>1e-12 or value!=float(alternate["edited_value"]):
                    raise ValueError(("incorrect edit result",phase,language,i))
            output.append([phase,language+"_seconds",*interval(times[language])])
            output.append([phase,language+"_bytes",*interval([int(r["bytes"])for r in samples])])
        ratio=[x/y for x,y in zip(times["fpp"],times["cpp"])]
        output.append([phase,"fpp_over_cpp_time",*interval(ratio)])
    for language in ("fpp","cpp"):
        full=buckets["full",language]
        if digest(work/(language+"-1-full"))!=full[0]["output_sha256"]:
            raise ValueError("verified binary differs from the timed build")
        print(language,"distinct builds",len(set(row["output_sha256"]for row in full)),flush=True)
    for scenario in ("stress","domain"):
        report=json.loads((work/scenario/"verification.json").read_text())
        if report["trials"]!=10 or report["functions_per_trial"]!=source["accepted"]:
            raise ValueError("incomplete numerical evaluation")
        if report["values"]!=10*source["outputs"] or report["different_class"] or report["mismatch"]:
            raise ValueError("output mismatch")
        if scenario=="domain" and (report["both_nonfinite"] or report["verified_assignments"]!=source["formulas"]):
            raise ValueError("nonfinite domain test or unverified assignments")
    dest.mkdir(parents=True,exist_ok=False)
    for name in ("builds.csv","environment.json"):
        shutil.copyfile(work/name,dest/name)
    for name in ("project.json","source.sha256"):
        shutil.copyfile(project/name,dest/name)
    shutil.copyfile(work/"fpp/fpp.lock",dest/"fpp.lock")
    for case in ("stress","domain"):
        (dest/case).mkdir()
        for name in ("verification.json","trials.csv","coverage.csv","issues.csv"):
            shutil.copyfile(work/case/name,dest/case/name)
    with (dest/"summary.csv").open("x",newline="")as stream:
        writer=csv.writer(stream,lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(output)
    for row in output:print(*row)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ["project","work","dest"]:parser.add_argument(name,type=Path)
    summarize(**vars(parser.parse_args()))
