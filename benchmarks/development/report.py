"""Verify timestamps, source identity and held-out results. Never edit an event."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
from statistics import median,geometric_mean
import tempfile

from cases import TASKS,examples
from study import read,schedule,digest,serialize,sha
from check import LANGUAGES,details,evaluate


def csv_table(path,rows):
    with path.open("x",newline="")as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader();w.writerows(rows)


def audit(root,out,replay):
    events=read(root)
    initial=events[0]
    order=schedule()
    if sha((serialize(order)+"\n").encode())!=initial["order"]:
        raise ValueError("task order changed")
    with tempfile.TemporaryDirectory(prefix="F++ development check ")as path:
        working=Path(path)
        samples=examples(working/"inputs")
        if sha((serialize(samples)+"\n").encode())!=initial["cases"]:
            raise ValueError("fixture mismatch")
        recordings=[]
        current=None;attempts=[]
        last=0
        for item in events[1:]:
            expected=order[len(recordings)]
            assert all(item[k]==expected[k]for k in expected)
            if item["event"]=="start":
                if current is not None:raise ValueError("overlapping clocks")
                current=item
                assert current["monotonic_ns"]>last
                attempts=[]
                continue
            assert current is not None and item["event"]=="attempt"
            last=item["monotonic_ns"]
            assert current["monotonic_ns"]<item["submitted_ns"]<last
            assert last-current["monotonic_ns"]==item["elapsed_ns"]
            assert item["compile_ns"]+item["run_ns"]<=last-item["submitted_ns"]
            assert item["attempt"]==len(attempts)+1
            draft=root/"drafts"/item["draft"]
            assert digest(draft)==item["source_sha256"]
            attempts.append(item)
            if not item["passed"]:continue
            assert item["ran"]==10 and item["bad"]==0
            lang=item["language"];task=item["task"]
            accepted=root/"accepted"/task/("main."+LANGUAGES[lang])
            if digest(accepted)!=item["source_sha256"]:raise ValueError("accepted source changed")
            if replay:
                for phase in ("development","held"):
                    result,msg=evaluate(task,lang,accepted,working/(phase+str(item["number"])),
                                        working/"inputs",samples,phase)
                    if not result["passed"]:raise RuntimeError((task,lang,phase,result,msg))
            compile_ns=sum(a["compile_ns"]for a in attempts)
            run_ns=sum(a["run_ns"]for a in attempts)
            record=dict(**expected,total_seconds=item["elapsed_ns"]/1e9,
                        build_seconds=compile_ns/1e9,run_seconds=run_ns/1e9,
                        other_seconds=(item["elapsed_ns"]-compile_ns-run_ns)/1e9,
                        failed_attempts=len(attempts)-1,compile_errors=sum(a["reason"]=="compile"for a in attempts),
                        failing_examples=sum(a["bad"]for a in attempts),**details(lang,accepted),
                        sha256=item["source_sha256"])
            recordings.append(record)
            print("PASS",item["number"],task,lang,record["total_seconds"],flush=True)
            current=None
        if current is not None or len(recordings)!=len(order):raise ValueError("timing series is incomplete")
    out.mkdir(exist_ok=False,parents=True)
    csv_table(out/"programs.csv",recordings)
    tasks=[]
    for spec in TASKS:
        name=spec["id"]
        times={r["language"]:r["total_seconds"]for r in recordings if r["task"]==name}
        tasks.append(dict(task=name,area=spec["area"],fpp_seconds=times["fpp"],python_seconds=times["python"],
                 go_seconds=times["go"],vs_python=times["fpp"]/times["python"],vs_go=times["fpp"]/times["go"],
                 vs_faster=times["fpp"]/min(times["go"],times["python"])))
    csv_table(out/"tasks.csv",tasks)
    rng=random.Random(849132)
    summaries=[]
    for method in ("vs_python","vs_go","vs_faster"):
        values=[r[method]for r in tasks]
        dist=sorted(median(rng.choices(values,k=len(values)))for _ in range(10000))
        summaries.append(dict(comparison=method,n=len(tasks),median=median(values),geometric_mean=geometric_mean(values),
                              bootstrap_low=dist[249],bootstrap_high=dist[9749],best=min(values),worst=max(values),
                              pass_count=sum(x<=1.10 for x in values),time_pass=int(median(values)<=1.10)))
    csv_table(out/"ratios.csv",summaries)
    languages=[]
    for tag in LANGUAGES:
        sample=[r for r in recordings if r["language"]==tag]
        sum_key=lambda key:sum(r[key]for r in sample)
        languages.append(dict(language=tag,tasks=len(sample),total_seconds=sum_key("total_seconds"),
                     median_seconds=median(r["total_seconds"]for r in sample),build_seconds=sum_key("build_seconds"),
                     run_seconds=sum_key("run_seconds"),failed_attempts=sum_key("failed_attempts"),
                     compile_errors=sum_key("compile_errors"),failing_examples=sum_key("failing_examples"),
                     formatted_lines=sum_key("formatted_lines"),raw_lines=sum_key("raw_lines"),
                     source_bytes=sum_key("source_bytes"),direct_module_references=sum_key("module_count"),
                     third_party_references=sum_key("third_party_count")))
    csv_table(out/"languages.csv",languages)
    manifest=dict(timing_signature=events[-1]["checksum"],programs=len(recordings),twenty_inputs_rechecked=bool(replay),
                  tasks=len(tasks),cases=len(samples),attempts=sum(e["event"]=="attempt"for e in events),
                  strict_gate_verified=bool(replay)and bool(summaries[-1]["time_pass"]))
    (out/"result.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(manifest)
    print(summaries)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("session",type=Path)
    ap.add_argument("out",type=Path)
    ap.add_argument("--timings-only",action="store_true")
    options=ap.parse_args()
    audit(options.session.resolve(),options.out.resolve(),not options.timings_only)
