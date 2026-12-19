"""M5 simulation of the generated per-thread IR, plus optional NVIDIA assembly.

The native test models the built-in thread indices. It does not emulate GPU
hardware. Specify --directory to keep the PTX files for a separate ptxas host.
"""
import argparse
import ctypes as ct
import hashlib
import os
from pathlib import Path
import random
import re
import subprocess as sp
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
FPP=ROOT/"fpp"
ARCHES=(70,75,80,86,89,90,100,120)
CASES={
    "map":(ct.c_float,[97*13,13],97*13),
    "matrix":(ct.c_float,[19*35,35*17],19*17),
    "affine":(ct.c_float,[19*35,35*17,17],19*17),
    "affine64":(ct.c_double,[29*7,7*13,13],29*13),
    "linear_relu":(ct.c_float,[7*13,13*11],7*11),
    "matrix64":(ct.c_double,[29*7,7*13],29*13),
    "single":(ct.c_float,[1,1],1),
    "step":(ct.c_double,[257,255,255,255],255),
}


def simulate(source,kind,counts,num,d):
    ir=sp.check_output([FPP,"nvvm",source],text=True)
    assert ir.count("define ptx_kernel void @fplus(")==1
    assert "icmp ult i64 %i, "+str(num)+"\n" in ir
    # Keep all coordinate math, bounds, loads, arithmetic and writes. Replace
    # only the implicit thread registers and device address space for the CPU.
    ir=re.sub(r'^target triple = .*\n|^declare i32 @llvm\.nvvm.*\n','',ir,flags=re.M)
    ir=re.sub(r'^  %(lane|block|size) = call i32 @llvm\.nvvm.*\n','',ir,flags=re.M)
    ir=ir.replace('define ptx_kernel void @fplus(','define void @thread(i32 %lane, i32 %block, i32 %size, ')
    assert 'llvm.nvvm' not in ir
    (d/"device.ll").write_text(ir)
    sp.run([FPP,"kernel",source,"-o",d/"ref.f90"],check=True)
    sp.run(["clang","-Wno-override-module","-O2","-fPIC","-ffp-contract=off","-c",
            d/"device.ll","-o",d/"device.o"],check=True)
    lib=d/(source.stem+".dylib")
    sp.run(["gfortran","-O2","-ffp-contract=off","-fno-fast-math","-fPIC",
            "-dynamiclib" if sys.platform=="darwin" else "-shared",
            d/"device.o",d/"ref.f90","-o",lib],check=True)
    m=ct.CDLL(str(lib))
    args=[ct.POINTER(kind)]*(len(counts)+1)
    m.fplus.argtypes=args
    m.thread.argtypes=[ct.c_uint32]*3+args
    m.fplus.restype=m.thread.restype=None
    digest=hashlib.sha256()
    for trial,width in enumerate([1,13,32,63,64,96,128,192,256,512]):
        rng=random.Random(31281+trial)
        inputs=[(kind*n)(*(rng.uniform(-.8,.8) for _ in range(n)))for n in counts]
        before=[bytes(x)for x in inputs]
        result=(kind*num)()
        m.fplus(*inputs,result)
        sentinel=-133.25
        output=(kind*(num+2))(*([sentinel]*(num+2)))
        address=ct.cast(ct.byref(output,ct.sizeof(kind)),ct.POINTER(kind))
        blocks=list(range((num+width-1)//width+1))
        rng.shuffle(blocks)
        for b in blocks:
            for x in range(width):
                m.thread(x,b,width,*inputs,address)
        m.thread(width-1,0x7fffffff,width,*inputs,address)
        assert output[0]==sentinel and output[-1]==sentinel
        actual=ct.string_at(address,ct.sizeof(result))
        assert before==[bytes(x) for x in inputs]
        assert actual==bytes(result),(source,trial)
        digest.update(actual)
    print("HOST_IR",source.name,10,num*10,digest.hexdigest(),flush=True)


def main():
    if sys.platform=="darwin":
        import platform
        os.environ.setdefault("MACOSX_DEPLOYMENT_TARGET",".".join(platform.mac_ver()[0].split(".")[:2]))
    parser=argparse.ArgumentParser()
    parser.add_argument("--directory",type=Path)
    parser.add_argument("--ptxas",type=Path)
    opts=parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        d=Path(temp)
        output=opts.directory or d/"cases"
        output.mkdir()
        for name,case in CASES.items():
            source=(ROOT/"examples/waves/step.fplus")if name=="step"else HERE/(name+".fplus")
            simulate(source,*case,d)
            for arch in ARCHES:
                file=output/f"{arch}_{name}.ptx"
                sp.run([FPP,"ptx",source,"--target",f"sm_{arch}","-o",file],check=True)
                asm=file.read_text()
                assert ".visible .entry fplus(" in asm and f".target sm_{arch}" in asm
                assert "ld.global" in asm and "st.global" in asm and "fma." not in asm
                assert ".approx." not in asm and set(re.findall(r"%(?:n?tid|ctaid)\.x",asm))=={"%tid.x","%ctaid.x","%ntid.x"}
                if opts.ptxas:
                    sp.run([opts.ptxas,"-O3",f"-arch=sm_{arch}","--fmad=false",file,
                            "-o",output/f"{arch}_{name}.cubin"],check=True)
        bad=d/"bad.fplus"
        bad.write_text("a=input(16)\nexport(sum(a))\n")
        invalid=sp.run([FPP,"ptx",bad],capture_output=True)
        assert invalid.returncode and b"FPP1501" in invalid.stderr
        assert sp.run([FPP,"ptx",HERE/"map.fplus","--target","sm_invalid"],capture_output=True).returncode==2
        for tail in ("b=input(4,5)\nexport(x@w+b)", "b=input64(5)\nexport(x@w+b)",
                     "b=input(4,1)\nexport(x@w+b)", "b=input(5)\nexport(relu(x@w+b*2))"):
            bad.write_text("x=input(4,7)\nw=input(7,5)\n"+tail+"\n")
            invalid=sp.run([FPP,"ptx",bad],capture_output=True)
            assert invalid.returncode==1 and b"FPP1501" in invalid.stderr, invalid
        print("PASS 64 PTX emissions, 6 rejections, 80 host IR launches and guards")


if __name__=="__main__":
    main()
