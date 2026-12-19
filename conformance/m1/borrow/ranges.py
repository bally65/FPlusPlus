"""Enumerate small, overlapping and adjacent live ranges in both F++ borrow profiles."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
from itertools import product
import argparse, json, os, subprocess as sp, tempfile
from concurrent.futures import ThreadPoolExecutor
N=4
PROFILES={"checked":("--borrow-check",),"m1":("--std=m1","--system")}
def programs():
    prefix="import memory as m\nx=m.allocate_buffer(8,16,0).value\n"
    release="assert m.release_buffer(x).ok\n"
    parent="p=m.borrow(x,2,4).value\n"
    spans=[(i,n) for i,n in product(range(N+1), repeat=2) if i+n<=N]
    for kind in ("direct","siblings","expired"):
        base=prefix+(parent if kind=="siblings" else "")
        op="m.subview(p" if kind=="siblings" else "m.borrow(x"
        for (i,n),(j,k) in product(spans,repeat=2):
            # Independent finite-set specification, including empty views.
            overlap=bool(set(range(i,i+n)).intersection(range(j,j+k)))
            expected="FPP1608" if overlap and kind!="expired" else "ok"
            first=f"a={op},{i},{n}).value\n"
            second=f"b={op},{j},{k}).value\n"
            access_a=f"assert a.length=={n}\n"
            access_b=f"assert b.length=={k}\n"
            sequence=access_a+second if kind=="expired" else second+access_a
            yield kind,expected,base+first+sequence+access_b+release
    for scope in ("parent","direct_bounds"):
        for i,n in product(range(-1,N+2),repeat=2):
            enter=parent if scope=="parent" else ""
            op="m.subview(p" if scope=="parent" else "m.borrow(x"
            size=N if scope=="parent" else 8
            valid=min(i,n)>=0 and i+n<=size
            yield scope,"ok" if valid else "FPP1607",prefix+enter+f"print({op},{i},{n}).ok)\n"+release

def execute(root,out):
    fpp=root/"fpp"
    fixture=list(programs())
    rows=[]
    with tempfile.TemporaryDirectory(prefix="fpp-views-") as folder:
        tmp=Path(folder)
        env={**os.environ,"FPLUS_BUILD_DIR":str(tmp/"build"),"PYTHONDONTWRITEBYTECODE":"1"}
        for k in ("FPLUS_MODULE_DIR","FPLUS_PACKAGE_DIR","FPLUS_LSP_OVERLAY"):
            env.pop(k,None)
        sp.run([fpp,"compiler-path"],env=env,cwd=tmp,check=True,stdout=sp.DEVNULL,timeout=120)
        def one(item):
            j,(kind,expected,source)=item
            path=tmp/f"ranges_{j}.fplus"
            path.write_text(source)
            pair=[]
            for profile,flags in PROFILES.items():
                p=sp.run([fpp,"check",path,*flags,"--diagnostics=json"],env=env,cwd=tmp,
                         capture_output=True,text=True,timeout=60)
                actual="ok"
                if p.returncode:
                    if p.returncode!=1:
                        raise RuntimeError((p.returncode,p.stderr))
                    record,=json.loads(p.stderr)
                    actual=record["code"]
                if actual!=expected:
                    raise ValueError((profile,kind,expected,actual,source,p.stderr))
                pair.append([j,profile,kind,actual,sha256(source.encode()).hexdigest()])
            return pair
        with ThreadPoolExecutor(max_workers=3) as pool:
            for group in pool.map(one,enumerate(fixture)):
                rows.extend(group)
                if len(rows)%300==0:
                    print("PASS",len(rows),flush=True)
    totals=Counter(row[3] for row in rows)
    summary={"capacity":N,"source_manifest":sha256((root/"MANIFEST.sha256").read_bytes()).hexdigest(),
             "generator":sha256(Path(__file__).read_bytes()).hexdigest(),"programs":len(fixture),"checks":len(rows),
             "profiles":PROFILES,"decisions":totals,"cases":rows}
    out.write_text(json.dumps(summary,ensure_ascii=False,separators=(",",":"))+"\n")
    print("PASS",len(rows),dict(totals),sha256(out.read_bytes()).hexdigest())
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    if args.output.exists(): raise FileExistsError(args.output)
    execute(args.source.resolve(),args.output.resolve())
