"""Paired finite-value comparison of all ported helpers; no output filtering."""
from pathlib import Path
import argparse,csv,hashlib,json,math,os,struct,subprocess as sp,time
from collections import Counter
from statistics import median

def read_results(path):
    by={}
    for row in path.read_text().splitlines():
        if not row.strip():continue
        label,*fields=row.split()
        if not label.startswith('k') or not label[1:].isdigit() or label in by:
            raise ValueError((path,row[:100]))
        by[label]=list(map(float,fields))
    return by


def run(binary,data,out):
    start=time.perf_counter_ns()
    with out.open("w")as f:
        result=sp.run([binary.resolve(),data.resolve()],capture_output=False,stdout=f,stderr=sp.PIPE,timeout=900)
    elapsed=time.perf_counter_ns()-start
    if result.returncode:
        raise RuntimeError((binary,data,result.returncode,result.stderr[-650:]))
    return elapsed,read_results(out)


def bits(x):
    return struct.pack("<d",x)


def classification(x):
    if math.isnan(x):return "nan"
    if math.isinf(x):return "+infinity" if x>0 else "-infinity"
    return "finite"


def table(path,records):
    with path.open("w",newline="")as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def validate(project,inputs,cpp,fpp,out):
    with (project/"functions.tsv").open()as f:
        funcs=list(csv.DictReader(f,delimiter="\t"))
    indexed={"k"+row["id"]:row for row in funcs}
    out.mkdir(parents=True,exist_ok=False)
    results=[];issues=[];by_id={k:Counter()for k in indexed}
    with (inputs/"inputs.csv").open()as batches:
        for data in csv.DictReader(batches):
            seed=int(data["seed"])
            name=f"test{seed}"
            src=inputs/(name+".csv")
            if hashlib.sha256(src.read_bytes()).hexdigest()!=data["sha256"]:
                raise ValueError("input digest mismatch")
            methods=[("fpp",fpp),("cpp",cpp)]
            if seed%2==0:methods.reverse()
            records={}
            times={}
            for tag,exe in methods:
                times[tag],records[tag]=run(exe,src,out/f"{name}-{tag}.txt")
                if set(records[tag])!=set(indexed):
                    raise ValueError((tag,"case IDs differ"))
            trial=Counter();largest=0.;absmax=0.
            cpp_sha,fpp_sha=hashlib.sha256(),hashlib.sha256()
            for key,desc in indexed.items():
                ref=records["cpp"][key]
                got=records["fpp"][key]
                if len(ref)!=len(got) or len(ref)!=int(desc["output_count"]):
                    raise ValueError((key,"result shape",len(ref),len(got)))
                check=by_id[key]
                all_finite=True
                for pos,(x,y) in enumerate(zip(ref,got)):
                    cpp_sha.update(bits(x));fpp_sha.update(bits(y))
                    trial["values"]+=1;check["values"]+=1
                    cx=classification(x);cy=classification(y)
                    if cx!=cy:
                        kind="different_class";all_finite=False
                    elif cx!="finite":
                        kind="both_nonfinite";all_finite=False
                    else:
                        delta=abs(x-y)
                        bound=1.e-12+1.e-10*max(abs(x),abs(y))
                        scaled=delta/max(1.,abs(x),abs(y))
                        largest=max(largest,scaled);absmax=max(absmax,delta)
                        if bits(x)==bits(y):kind="bit_exact"
                        elif delta<=bound:kind="tolerance"
                        else:kind="mismatch"
                    check[kind]+=1;trial[kind]+=1
                    if kind not in ("bit_exact","tolerance"):
                        issues.append(dict(seed=seed,id=desc["id"],symbol=desc["symbol"],output=pos,
                                           status=kind,cpp=repr(x),fpp=repr(y)))
                if all_finite:
                    check["finite_trials"]+=1
            row=dict(seed=seed,functions=len(indexed),values=trial["values"],bit_exact=trial["bit_exact"],
                     within_tolerance=trial["tolerance"],mismatch=trial["mismatch"],different_class=trial["different_class"],
                     both_nonfinite=trial["both_nonfinite"],absolute_max=absmax,scaled_max=largest,
                     fpp_ns=times["fpp"],cpp_ns=times["cpp"],fpp_sha=fpp_sha.hexdigest(),cpp_sha=cpp_sha.hexdigest())
            print(seed,trial,"max scaled",largest,flush=True)
            results.append(row)
    table(out/"trials.csv",results)
    coverage=[dict(id=info["id"],symbol=info["symbol"],formula_lines=info["formula_lines"],
              trials=len(results),fully_finite=by_id[key]["finite_trials"],values=by_id[key]["values"],
              exact=by_id[key]["bit_exact"],tolerance=by_id[key]["tolerance"],
              both_nonfinite=by_id[key]["both_nonfinite"],mismatches=by_id[key]["different_class"]+by_id[key]["mismatch"])
              for key,info in indexed.items()]
    table(out/"coverage.csv",coverage)
    if issues:table(out/"issues.csv",issues)
    else:(out/"issues.csv").write_text("seed,id,symbol,output,status,cpp,fpp\n")
    finite=[r for r in coverage if not r["mismatches"] and r["fully_finite"]==len(results)]
    totals={k:sum(r[k]for r in results) for k in ("values","bit_exact","within_tolerance","both_nonfinite","mismatch","different_class")}
    totals.update(fully_finite_helpers=len(finite),functions_per_trial=len(indexed),trials=len(results),
                  verified_assignments=sum(int(r["formula_lines"])for r in finite),
                  abs_limit=1.e-12,relative_limit=1.e-10)
    print(totals,flush=True)
    (out/"verification.json").write_text(json.dumps(totals,indent=2)+"\n")
    if totals["different_class"]or totals["mismatch"]:
        raise SystemExit(1)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ["project","inputs","cpp","fpp","out"]:
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    validate(**vars(args))
