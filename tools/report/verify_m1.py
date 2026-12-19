"""Recheck published M1 evidence against source and raw results, without a network."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import subprocess as sp
import sys
from xml.etree import ElementTree

ROOT=Path(__file__).resolve().parents[2]
EVIDENCE=ROOT/"docs/results/m1"
CHECKS=EVIDENCE/"checks"
QUALITY=EVIDENCE/"quality"
M1=ROOT/"conformance/m1"
SPEC=ROOT/"spec/m1"
MODES={"cpu","debug","llvm","incremental","lto"}


def need(test,reason):
    if not test:
        raise ValueError(reason)


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def rows(p):
    with p.open(encoding="utf8",newline="")as f:
        return list(csv.DictReader(f,delimiter="\t" if p.suffix==".tsv" else ","))


def replay(relative,*args):
    r=sp.run([sys.executable,"-B",ROOT/relative,*args],text=True,capture_output=True,
             cwd=ROOT,timeout=120)
    if r.returncode:
        raise ValueError((relative,r.stdout[-400:],r.stderr[-500:]))
    return r.stdout


def contracts():
    table=rows(SPEC/"standards-matrix.tsv")
    need(len({r["requirement_id"]for r in table})==13,"P0 coverage")
    ids=[r["clause_or_operator"]for r in table]
    need(len(set(ids))==len(table)==21,"unique clauses")
    for row in table:
        for key in ("implementation_ref","test_ref","evidence_ref"):
            file=(ROOT/row[key]).resolve()
            need(file.is_relative_to(ROOT) and file.is_file(),(row["requirement_id"],key))
        need(row["current_status"] in ("partial","scoped") and row["known_limit"],"status")
    partial={r["requirement_id"]for r in table if r["current_status"]=="partial"}
    need(partial=={"NUM-01","NUM-04","AI-06","ENG-02","ENG-09"},"review scope")
    cases=read(M1/"language/productions.json")
    samples=read(CHECKS/"grammar.json")
    spec=re.findall(r"^\(\* (G\d+) \*\) (\w+) = ",(SPEC/"grammar.ebnf").read_text(),re.M)
    need(len(spec)==len(cases)==57 and len(samples)==114,"grammar size")
    for i,(rule,example) in enumerate(zip(spec,cases)):
        need(rule==(example["id"],example["production"]),"grammar ID")
        for n,outcome in enumerate(("accept","reject")):
            row=samples[2*i+n]
            need(row[:4]==[*rule,outcome,example["profile"]],"grammar observation")
            need(row[4]==sha256(example[outcome].encode()).hexdigest(),"different source")
            need(bool(re.fullmatch("FPP[0-9]{4}",row[5])) if n else row[5]=="","diagnostic")
    print("PASS 13 priorities, 21 clauses, 57 grammar pairs and 5 explicitly partial priorities")


def observations():
    receipt=read(CHECKS/"verification.json")
    meta=read(CHECKS/"source.json")
    need(receipt["input_manifest"]==meta["manifest"] and receipt["tier"]=="m5","M5 source receipt")
    expected=set("""doctor bootstrap quick spacing observations grammar feedback diagnostics integers range
      index-proof ownership cleanup ordering matrix session matrix-replay ieee-controls real-shapes packed
      arithmetic ieee shape-matrix array-upstream json-syntax json-object library provider thread-sanitizer""".split())
    expected.update("layout-"+m for m in MODES)
    test=receipt["tests"]
    need(len(test)==34 and {r["id"]for r in test}==expected,"M1 stages")
    need(all(r["ok"] and r["exit"]==0 and r["elapsed_ns"]>0 for r in test),"failed stages")
    data=read(CHECKS/"feedback.json")
    need(data["range_hint"][:3]==["FPP1201",3,10] and data["matmul_error"][1:3]==[3,7],"operator positions")
    need(len(set(data["formats"].values()))==1 and len(data["formats"])==4,"print formats")
    need(data["sum32"]==[16769024,16773120,16773120,16773120],"binary32 counterexample")
    source=data["hydrogen"]["energies_Ha"]
    need(set(source)=={"100","200","400","800","1600"} and min(data["hydrogen"]["orders"])>1.88,"grid")
    for n,value in source.items():
        reference=data["scipy"]["references"][n]
        need(abs(value-reference["e0"])==reference["abs_error"]<2e-12,"independent eigenvalue")
    shifts=read(CHECKS/"integers.json")
    need(set(shifts)==MODES-{"lto"} and all(s["shifts"]==26676 and s["conversions"]==222 and
         s["mixed"]==32 for s in shifts.values()),"integer conversion matrix")
    signed=rows(CHECKS/"signed/results.tsv")
    need(len(signed)==12 and all(len({r["digest"] for r in signed if r["test"]==key})==1
                                 for key in ["positive","negative"]),"signed differential")
    need(digest(M1/"language/checked_diff.py")==read(CHECKS/"signed/summary.json")["driver_sha256"],"arithmetic driver")
    f=read(CHECKS/"ieee.json")["modes"]
    need(set(f)==MODES and len({r["stdout_sha256"]for r in f.values()})==1,"IEEE bitwise equality")
    for entry in f.values():
        need(not entry["issues"] and entry["total"]==sum(entry["flags"].values())==116564,"MPFR corpus")
    idx=read(CHECKS/"index-proof.json")
    mat=read(CHECKS/"matmul_diff.json")
    need(set(idx)==MODES and len(mat["excluded"])==8,"matrix and index scope")
    for mode in MODES:
        need(idx[mode]=={"ok":240,"zero step in range":8,"tensor index out of bounds":120},mode)
        need(mat[mode]=={"ok":221,"cells":20076,"integer overflow":102,
                         "collection index out of bounds":9},mode)
    print("PASS 34 native stages, rebuilt examples, full-width ranges, 582820 IEEE probe cases and guarded matrices")


def arrays():
    s=read(CHECKS/"shapes/summary.json")
    items=rows(CHECKS/"shapes/cases.tsv")
    need(len(items)==s["cases"]==314 and s["counts"]=={"pass":314} and
         all(r["status"]=="pass" for r in items),"shapes")
    for name,fp in s["programs"].items():
        need(digest(M1/"arrays"/name)==fp,("array input",name))
    material=CHECKS/"official-array"
    records=(material/"cpu.jsonl").read_bytes()
    included=rows(material/"cpu-coverage.tsv")
    need(len(included)==len({s["node"]for s in included})==1386,"upstream inventory")
    for backend in ("cpu","llvm"):
        summary=read(material/(backend+".json"))
        need(summary["calls_sha256"]==sha256(records).hexdigest(),"adapter output disagreement")
        need(summary["coverage_sha256"]==digest(material/"cpu-coverage.tsv"),"selection changed")
        need(set(summary["passed"])=={r["node"]for r in included if r["result"]=="pass"},"upstream selection")
        need(len(summary["passed"])==23 and summary["not_run"]==1363 and
             sum("test_manipulation_functions.py" in n for n in summary["passed"])==13,"array scope")
        need(len(records.splitlines())==summary["calls"]==sum(summary["operations"].values()),"native call count")
        need(summary["adapter_sha256"]==digest(M1/"arrays/fpp_shape_namespace.py"),"adapter")
        need(summary["layout_sha256"]==digest(ROOT/"compiler/fxx/stdlib/layout.fplus"),"layout")
    print("PASS 314 shape checks, 23 upstream cases on both engines and 1363 explicitly outside scope")


def library():
    modules=sorted((ROOT/"compiler/fxx/stdlib").glob("*.fplus"))
    need(len(modules)==24 and [m.stem for m in modules]==[r["module"]for r in read(M1/"library/contracts.json")],
         "library inventory")
    for mode in ["cpu","llvm"]:
        tested=read(CHECKS/"library"/(mode+".json"))
        need(len(tested)==2*len(modules),"library case count")
        for i,module in enumerate(modules):
            for j,key in enumerate(["positive","negative"]):
                record=tested[i*2+j]
                need(record["module"]==module.stem and record["case"]==key and record["status"]=="pass" and
                     record["source_sha256"]==digest(module),module.name)
    for key in ("json-syntax","json-object"):
        meta=read(CHECKS/key/"summary.json")
        data=CHECKS/key/"cases.tsv"
        need(digest(data)==meta["sha256"] and len(rows(data))==636 and meta["skipped"]==0,"JSON records")
        need(digest(M1/"library"/meta["profile"])==meta["source_sha256"],key)
        for backend in ("GNU","LLVM"):
            counts=meta["counts"][backend]
            need(counts["n_pass"]==188 and counts["i_policy"]==35,"JSON rejection policy")
            if key=="json-syntax":
                need(counts["y_pass"]==95 and not meta["syntax_corpus_deviations"],"JSON grammar")
            else:
                need(counts["y_pass"]==93 and counts["y_fail"]==2 and meta["strict_object_contract"] and
                     meta["accept_reparse_problem"]==0,"strict object mapping")
    print("PASS 24 library modules and both JSON policies with two recorded duplicate-key deviations per backend")


def frequency(values,rounds):
    need(len(values)==24 and all(type(i) is int and i>=0 for i in values),"invalid histogram")
    need(all(sum(part)==rounds for part in (values[:4],values[4:8],values[8:])),"lost observation")
    need(values[0]==values[6]==values[18]==0,"forbidden interleaving")


def ownership():
    generator=M1/"borrow/ranges.py"
    ranges=read(CHECKS/"borrow-ranges.json")
    need(digest(generator)==ranges["generator"],"range generator changed")
    reference=runpy.run_path(str(generator))
    expected=[[j,profile,kind,result,sha256(program.encode()).hexdigest()]
              for j,(kind,result,program) in enumerate(reference["programs"]())
              for profile in reference["PROFILES"]]
    counts={key:sum(r[3]==key for r in expected) for key in ("ok","FPP1607","FPP1608")}
    need(ranges["programs"]==773 and ranges["checks"]==len(expected)==1546 and
         ranges["cases"]==expected and counts==ranges["decisions"]=={"ok":1166,"FPP1607":100,"FPP1608":280},
         "borrowed interval classifications")
    print("PASS 1546 static interval decisions in two profiles")
    order=read(CHECKS/"ordering.json")
    need([order["oracle"][k]["mask"]for k in ("SB","MP","IRIW")]==[14,11,64511],"SC masks")
    need(sum(s["schedules"]for s in order["oracle"].values())==192,"modeled schedules")
    need(set(order["histograms"])==MODES and order["rounds"]==10000,"M5 order coverage")
    control=read(CHECKS/"borrow.json")
    clean=read(CHECKS/"cleanup.json")
    need(len(control["rejects"])==37 and control["rejects"]["escaped"]==["FPP1601",11,5],"escape")
    need(control["rejects"]["deny"][0]=="FPP1404","native declarations")
    for mode in MODES:
        m=order["histograms"][mode]
        frequency(m["SB"]+m["MP"]+m["IRIW"],10000)
        need(control["execution"][mode]==[["BORROW-OK","4096"],["DYNAMIC-RANGE-OK"],["LIFETIME-OK","4096"]],mode)
        need(clean[mode]["cooperative_cancel"]==["CANCEL-OK  128"] and
             clean[mode]["ordering"]==clean["cpu"]["ordering"],"cleanup")
    print("PASS borrowing, 640 cooperative cancellations, 192 SC schedules and five 10000-round histograms")


def platforms():
    jobs=read(EVIDENCE/"hosts.json")
    need(len(jobs)==7 and len({j["id"]for j in jobs})==7,"host jobs")
    need(len({r["head_sha"] for r in jobs})==1 and jobs[0]["head_sha"]==read(CHECKS/"source.json")["revision"],"host revision")
    names=set()
    for job in jobs:
        need(job["status"]=="completed" and job["conclusion"]=="success" and
             job["html_url"].endswith("/job/"+str(job["id"])),"host conclusion")
        lines=job["checks"]
        machine=job["labels"][0]
        if job["name"].startswith("AMD"):
            need(sum(s.startswith("PASS Intel DG2 offline ")for s in lines)==3 and
                 sum(s.startswith("PASS AMD gfx1100 offline ")for s in lines)==3,"offline compilation")
            inputs=read(EVIDENCE/"opencl-engine.json")["kernels"]
            for k,v in inputs.items():
                if k.endswith(".cl"):
                    need(v+"  "+k in job["compile_inputs"],"different OpenCL kernels")
            continue
        names.add(machine)
        need(all(x in lines for x in ("IEEE-OK","LAYOUT-OK","M1-ABI-OK","SECURITY-OK","sqlite-pass")),machine)
        if machine.startswith("windows"):
            arch="AA64" if machine=="windows-11-arm" else "8664"
            need(len({s for s in lines if s.startswith("PASS M1 PE ") and s.endswith(" "+arch)})==17,machine)
            need(any("modified-packet rejection" in s for s in lines) and
                 any("first iteration of a 2**63-trip range" in s for s in lines),"Windows checks")
            raw,=[s for s in lines if s.startswith("M1_HIST ")]
            frequency(list(map(int,raw.split()[1].split(","))),1024)
        else:
            raw,=[s for s in lines if s.startswith("M1_ORDER ")]
            record=json.loads(raw[9:])
            need(record["rounds"]==2000,"host rounds")
            h=record["histograms"]["cpu"]
            frequency(h["SB"]+h["MP"]+h["IRIW"],2000)
            need(any("37 statically refused programs" in s for s in lines),"Unix borrow check")
            if machine.startswith("ubuntu"):
                need(sum(s.startswith("PASS M1 TSan")for s in lines)==2,"Linux TSan")
    need(names=={"windows-2025","windows-11-arm","ubuntu-24.04","ubuntu-24.04-arm","macos-15","macos-15-intel"},
         "host set")
    data=rows(EVIDENCE/"portable.csv")
    need(len(data)==50,"portable count")
    for seed in range(1,11):
        group=[r for r in data if int(r["seed"])==seed]
        need({r["target"]for r in group}=={"native","rosetta","wasm32","wasm32-simd","ios-out"} and
             len({r["hash"]for r in group})==1 and all(int(r["checked_values"])==261120 for r in group),"cross result")
    print("PASS six hosted CPUs, two offline graphics targets, ten sets of five native/translated/simulated targets")


def devices():
    t4=EVIDENCE/"t4-energy.json"
    raw=read(t4)
    payload=json.dumps(raw,separators=(",",":"),sort_keys=True).encode()
    need(sha256(payload).hexdigest()=="716f79dd9cb743a0c2044c3ce70ad59cfd258637c89a7700431f03efeaa762dd","T4 receipt")
    summary=json.loads(replay("ci/accelerator/energy.py","--verify",t4))
    need(all(r["positive_energy_deltas"]==27 and r["board_j_per_1000"]>0 for r in summary.values()),"telemetry")
    for label in ("paired1","recheck","engine"):
        path=EVIDENCE/("opencl-"+label+".json")
        replay("examples/opencl/run.py","--out",path)
        total=read(path)["summary"]
        need(total["events"]==600 and total["values"]==15560000,"OpenCL physical samples")
        for method in ("queued","blocking"):
            need(total[method]["adjusted"]==1,"device size limit")
    print("PASS T4 board energy, 33 events, 33 activity records and three paired OpenCL experiments")


def quality():
    suite=read(QUALITY/"results.json")
    need(len(suite["suites"])==len(set(suite["suites"]))==38 and suite["failed"]==0,"core groups")
    need(len(set(suite["stages"]))==12,"QA stages")
    coverage=read(QUALITY/"coverage/coverage.json")
    policy=read(ROOT/"compiler/fxx/tests/quality/policy.json")
    need(coverage["passed"] and coverage["rules"]==policy["instrumented_frontend"],"coverage criteria")
    files=rows(QUALITY/"coverage/files.csv")
    for key in ["lines","covered","functions","called","branches","taken"]:
        need(sum(int(row[key])for row in files)==coverage[key],key)
    for numerator,denominator,label in (("covered","lines","executable_line"),
                                         ("called","functions","function"),("taken","branches","taken_branch")):
        value=100*coverage[numerator]/coverage[denominator]
        need(value>=coverage["rules"]["minimum_"+label+"_percent"],label)
    seeds=read(QUALITY/"generated/grammar.json")
    need(seeds["positive"]==seeds["negative"]==5000,"generated corpus")
    properties=rows(QUALITY/"generated/properties.csv")
    need(len(properties)==50 and {(int(r["trial"]),r["engine"])for r in properties
           if r["programs"]=="32" and r["success"]=="1"}=={(i,m)for i in range(1,11) for m in MODES},"property groups")
    for r in rows(QUALITY/"coverage/corpus.csv"):
        if not r["source"].startswith("temporary/"):
            old=ROOT/"benchmarks/results/preview12"/(r["source"]+".source")
            need(digest(old if old.is_file() else ROOT/r["source"])==r["source_sha256"],r["source"])
    checks=(QUALITY/"sanitizers.log").read_text()
    need(checks.count("0 handles, 0 live or retained buffer bytes")==2 and
         checks.count("inserted access checks, 10 runs")==6,"native sanitizers")
    print("PASS 38 core groups, 12 QA stages, compiler coverage, 10000 generated cases, 50 executable batches and sanitizers")


def check_chart():
    # Keep the historical evidence checker usable without a compiler. The F++
    # renderer is exercised separately against exactly these published bytes.
    chart=ROOT/"assets/m1-matrix.svg"
    need(digest(chart)=="4e09cc2e2398bd0e759d2e76a3bd72e586e626d2bdd6b76caf52472d465b73c3","published chart")
    svg=ElementTree.parse(chart)
    dots=[(p.get("cx"),p.get("cy")) for p in svg.findall("{*}circle") if p.get("cy")!="165"]
    lines=[p.get("d") for p in svg.findall("{*}path") if p.get("stroke-width")=="2.6"]
    labels={(p.get("x"),p.get("y")):p.text for p in svg.findall("{*}text")}
    need(len(dots)==len(lines)==24,"paired chart geometry")
    for i in range(3):
        folder=ROOT/f"benchmarks/results/m1/round{i+1}"
        cpu=read(folder/"setup.json")["machine"]["cpu"].split()[2]
        need(labels[str(60+205*i),"171"]=="EPYC "+cpu,"host label")
        block=[r for r in rows(folder/"summary.csv") if r["language"]=="fpp" and r["variant"]!="packed"]
        need(len(block)==8 and all(r["threshold"]=="strong" for r in block),"chart coverage")
        for row in block:
            dim=(128,256,512,1024).index(int(row["n"]))
            variant=("naive","reordered").index(row["variant"])
            index=6*dim+3*variant+i
            y=275+86*dim+40*variant+10*(i-1)
            a,x,b=(212+33*float(row[k]) for k in ("lower","paired_speedup","upper"))
            need(212<=a<=x<=b<=641 and dots[index]==(f"{x:.2f}",str(y)),"chart point")
            need(lines[index]==f"M{a:.2f} {y:.1f}L{b:.2f} {y:.1f}","chart interval")


def performance():
    replay("conformance/m1/matmul/replay.py")
    check_chart()
    reordered=[]
    for i in range(1,4):
        table=rows(ROOT/f"benchmarks/results/m1/round{i}/summary.csv")
        cells={(int(r["n"]),r["language"],r["variant"]):r for r in table}
        for n in (128,256,512,1024):
            for lang in ("fpp","rattle"):
                need(float(cells[n,lang,"reordered"]["kernel_ms"])<float(cells[n,lang,"naive"]["kernel_ms"]),
                     "faster loop order changed")
            reordered.append(cells[n,"fpp","reordered"])
    for field,digits,bounds in (("paired_speedup",2,(3.33,3.94)),("wall_speedup",3,(1.004,2.170))):
        values=[float(r[field]) for r in reordered]
        need((round(min(values),digits),round(max(values),digits))==bounds,field)
    need(min(float(r["slowest_ratio"]) for r in reordered)>2.33,"slowest recorded reordered pair")
    print("PASS 120 i-k-j kernel pairs with both original loop orders retained")
    for i in range(1,4):
        record=ROOT/f"benchmarks/results/m1/scalar{i}/times.json"
        replay("conformance/m1/feedback/time_cases.py","--json",record)
    replay("conformance/m1/feedback/frontend.py","--replay",ROOT/"benchmarks/results/m1/host-build.json")
    for phase in ("before","after"):
        replay("conformance/m1/feedback/dense.py","--json",ROOT/f"benchmarks/results/m1/dense-{phase}.json")
    pair=ROOT/"benchmarks/results/m1/dense-pair.json"
    need(digest(pair)=="c4ad6b9a0537d74b44a19ad83f93d3318151197e2d21387cca62b0c9d40714c3","two-state data")
    replay("conformance/m1/feedback/dense.py","--pair","--json",pair)
    print("PASS 60 two-state application builds and ten fresh builds including compiler construction")
    signatures=("c6766c78d69dc83679230f4babbab76bf8862931147867c1fc3c023d2974c105",
                "63be8a0d187a0fd16fd44b2b556fc379eba01473fc08aaf3109a32d49feb4ade",
                "228456daf76f5632c20e06ecd997b8865ee54faf03cbf0403f40df0502aeed7b")
    wins={32:0,128:0,256:0,512:0}
    for i,signature in enumerate(signatures,1):
        report=ROOT/f"benchmarks/results/m1/batch/round{i}.json"
        need(digest(report)==signature,"M5 reuse observations")
        replay("benchmarks/m1_batch/measure.py","--json",report)
        record=read(report)
        if i==1:
            reference=record["verified"]
        need(record["verified"]==reference and sum(x["cells"] for x in reference.values())==1859584,
             "batch output changed")
        for row in record["rows"]:
            wall={r["mode"]:r["wall_ns"] for r in row["measurements"]}
            wins[row["n"]]+=int(wall["single"]>wall["batch"])
    need(wins=={32:45,128:45,256:44,512:43},"batch wins and losses")
    print("PASS 180 M5 launch pairs including three losses and identical cross-run output digests")
    print("PASS matrix, scalar and dense hydrogen measurements reconstructed from trial records")


if __name__=="__main__":
    contracts()
    observations()
    arrays()
    library()
    ownership()
    platforms()
    devices()
    quality()
    performance()
    print("PASS public M1 evidence and limitations")
