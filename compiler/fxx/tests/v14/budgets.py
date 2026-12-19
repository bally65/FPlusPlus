#!/usr/bin/env python3
"""Generate non-default and boundary cases for each configurable language budget."""
import argparse,os,subprocess,tempfile
from pathlib import Path

driver=Path(__file__).resolve().parents[4]/'fpp'
def check(d,name,text,limit,small,large,opts,kind="run"):
    src=d/(name+".fplus")
    src.write_text(text)
    env={**os.environ,limit:str(small)}
    probe="kernel" if kind=="kernel" else "check"
    result=subprocess.run([driver,probe,src],env=env,capture_output=True,text=True)
    assert result.returncode!=0 and limit in result.stderr,(limit,small,result.stderr[:540])
    for mode in opts:
        args=[driver,kind,src,'--'+mode]
        if kind=="kernel":args=[driver,"kernel",src,"-o",d/"generated.f90"]
        subprocess.run(args,env={**os.environ,limit:str(large)},check=True,timeout=120)
        if kind=="kernel":
            subprocess.run(["gfortran","-fsyntax-only",d/"generated.f90"],check=True)
            break
    print(name,limit,small,"rejected",large,"accepted",flush=True)

def suite(d,opts):
    key="sample_"+"x"*376
    check(d,"identifier",f"{key}=7\n{key}_b=8\nassert {key} + {key}_b == 15\n","FPP_MAX_IDENTIFIER",255,512,opts)
    n=144
    params=",".join(f"p{j}: i64" for j in range(n))
    vals=",".join(str(j)for j in range(n))
    src=f"def at({params}) -> i64:\n    return p0+p{n-1}\nassert at({vals})=={n-1}\n"
    check(d,"signature",src,"FPP_MAX_PARAMS",128,160,opts)
    n=298
    src="struct Large:\n"+"".join(f"    item{i}: i64\n"for i in range(n))
    vals=",".join(str(i) for i in range(n))
    src+=f"big = Large({vals})\nassert big.item{n-1}=={n-1}\n"
    check(d,"fields",src,"FPP_MAX_FIELDS",256,320,opts)
    src="".join("    "*i+"if int_arg(1,1):\n"for i in range(30))+"    "*30+"assert 1\n"
    check(d,"control",src,"FPP_MAX_NESTING",20,64,opts)
    check(d,"power","assert f64(1.0)**26 == f64(1.0)\n","FPP_MAX_POWER",16,64,opts)
    shape=",".join(["1"]*511+["int_arg(1,2)"])
    source=f"t=arange({shape})\nassert rank(t)==512\nassert size(t)==2\nassert flatten(t)[1]==1\n"
    check(d,"axes",source,"FPP_MAX_RANK",256,512,opts)
    source="".join(f"a{i}=input(8)\n"for i in range(36))
    source+="export("+"+".join(f"a{i}" for i in range(36))+")\n"
    check(d,"abi",source,"FPP_MAX_PARAMS",32,64,opts,kind="kernel")
    extra="".join(f"struct Data{i}:\n    id: i64\n    text: str\n"for i in range(70))
    extra+="".join(f"def ref{i}(obj: Data{i}) -> str:\n    return obj.text\n"for i in range(80) if i<70)
    extra+='assert ref0(Data0(1,"abc")) == "abc"\nassert ref69(Data69(2,"中文")) == "中文"\n'
    src=d/"tables.fplus";src.write_text(extra)
    for mode in opts:subprocess.run([driver,"run",src,"--"+mode],check=True)
    print("70 records, 70 functions, symbol and type table growth passed")

if __name__=="__main__":
    arg=argparse.ArgumentParser()
    arg.add_argument("--m5",action="store_true")
    modes=["debug","cpu"]
    if arg.parse_args().m5: modes.append("llvm")
    with tempfile.TemporaryDirectory() as directory:suite(Path(directory),modes)
