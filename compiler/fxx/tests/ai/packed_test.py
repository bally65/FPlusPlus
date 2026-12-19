"""Independent packet and arithmetic checks. Standard Python 3 library only."""
from pathlib import Path
import hashlib
import math
import random
import struct
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
FPP = HERE.parents[1]/"fpp"


def header(kind, dims, group=0):
    return struct.pack("<4sBBHI"+"I"*len(dims),b"FPT1",kind,0,len(dims),group,*dims)


def f32(x):
    return struct.unpack("<f",struct.pack("<f",x))[0]


def bits_to_f32(x):
    return struct.unpack("<f",struct.pack("<I",x))[0]


def to_half(x):
    if math.isnan(x):
        return 0x7e00 | (0x8000 if math.copysign(1,x)<0 else 0)
    try:
        return struct.unpack("<H",struct.pack("<e",x))[0]
    except OverflowError:
        return 0xfc00 if x<0 else 0x7c00


def to_bfloat(raw):
    if raw & 0x7fffffff > 0x7f800000:
        return ((raw>>16)&0x8000)|0x7fc0
    return (raw + 0x7fff + ((raw>>16)&1)) >> 16


def source():
    # Reversible, all encoding classes, exact ties for every upper half-word.
    rng=random.Random(61228)
    raw=[rng.getrandbits(32) for _ in range(65536)]
    raw.extend((i<<16)|0x8000 for i in range(65536))
    raw.extend((0,0x80000000,1,0x80000001,0x7f800000,0xff800000,0x7fc12345))
    # Exhaust every positive finite binary16 interval and both neighbors.
    values=[struct.unpack("<e",struct.pack("<H",j))[0] for j in range(0x7c00)]
    for lo,hi in zip(values,values[1:]):
        u=struct.unpack("<I",struct.pack("<f",(lo+hi)*0.5))[0]
        raw.extend([u-1,u,u+1])
    for x in [65504.,65519.,65520.,65521.,-65520.,-65519.]:
        raw.append(struct.unpack("<I",struct.pack("<f",x))[0])
    n=len(raw)
    payload=header(3,[n])+struct.pack("<%dI"%n,*raw)
    f16=header(1,[n])+struct.pack("<%dH"%n,*(to_half(bits_to_f32(x)) for x in raw))
    bf16=header(2,[n])+struct.pack("<%dH"%n,*(to_bfloat(x) for x in raw))
    return n,payload,f16,bf16


def integers(data,bits,group):
    out=bytearray(header(bits,[len(data),len(data[0])],group))
    f=bytearray(header(3,[len(data),len(data[0])]))
    top=(1<<(bits-1))-1
    for row in data:
        for off in range(0,len(row),group):
            piece=row[off:off+group]
            peak=max(map(abs,piece))
            scale=max(2.0**-126,f32(peak/top)) if peak else 1.0
            if scale*top > bits_to_f32(0x7f7fffff):
                scale=bits_to_f32(struct.unpack("<I",struct.pack("<f",scale))[0]-1)
            out+=struct.pack("<f",scale)
            codes=[]
            for value in piece:
                q=math.floor(abs(f32(value/scale))+0.5)
                q=min(top,q)*(-1 if value<0 else 1)
                codes.append(q % (1<<bits))
                f+=struct.pack("<f",scale*q)
            if bits==4:
                codes+=[0]
                out.extend(a+16*b for a,b in zip(codes[0::2],codes[1::2]))
            else:
                out.extend(codes)
    return bytes(out),bytes(f)


def check(mode,d,examples):
    exe,small=d/"roundtrip",d/"cases"
    for name,binary in (("roundtrip",exe),("packed",small)):
        sp.run([FPP,"build",HERE/(name+".fplus"),"--"+mode,"-o",binary],check=True)
    for k in (1,2,3,4,5,6,7,11,17,31):
        p=sp.run([small,str(k)],capture_output=True,text=True)
        if p.returncode or "packed-pass" not in p.stdout:
            raise ValueError((k,p.stderr,p.stdout))
    src,store=d/"source",d/"out"
    def run(op,packet,group=64,fail=False):
        for ext in {0: [".f16",".bf16",".f32"], 3: [".q4",".q8"]}.get(op, [""]):
            store.with_suffix(ext).unlink(missing_ok=True)
        src.write_bytes(packet)
        p=sp.run([exe,str(op),src,store,str(group)],capture_output=True)
        if fail:
            if p.returncode<=0 or b"F++ " not in p.stderr or b"output file" in p.stderr:
                raise AssertionError((op,packet[:24],p.returncode,p.stderr))
        elif p.returncode:
            raise RuntimeError(p.stderr)
    n,raw,half,bf=examples
    run(0,raw)
    for ext,expected in [("f16",half),("bf16",bf),("f32",raw)]:
        got=store.with_suffix("."+ext).read_bytes()
        if got!=expected:
            i=next((i for i,(x,y) in enumerate(zip(expected,got)) if x!=y),-1)
            raise AssertionError(("encoding",ext,i,expected[i:i+6],got[i:i+6]))
    for op in (1,2):
        payload=header(op,[65536])+struct.pack("<65536H",*range(65536))
        run(op,payload)
        decoded=store.read_bytes()
        assert decoded[:16]==header(3,[65536]) and len(decoded)==16+65536*4
        for i,(u,) in enumerate(struct.iter_unpack("<I",decoded[16:])):
            if op==1:
                x=struct.unpack("<e",struct.pack("<H",i))[0]
                expected=struct.unpack("<I",struct.pack("<f",x))[0]
            else:
                expected=i<<16
            if math.isnan(bits_to_f32(expected)):
                assert math.isnan(bits_to_f32(u)) and u>>31==expected>>31 and u&(1<<22)
            elif u!=expected:
                raise AssertionError((op,i,hex(u),hex(expected)))
    rng=random.Random(51)
    nq=0
    for width in [1,5,11,64,131,511]:
        values=[[f32(rng.uniform(-7,7)) for _ in range(width)] for _ in range(8)]
        values+= [[0.0]*width,[bits_to_f32(0x7f7fffff)]*width,[2**-135]*width]
        values+= [[float((i%15)-7)/2 for i in range(width)]]
        original=header(3,[len(values),width])+b"".join(struct.pack("<%df"%width,*row) for row in values)
        for g in (1,3,16,64,4096):
            run(3,original,g)
            for bits in (4,8):
                exact,expanded=integers(values,bits,g)
                assert store.with_suffix(".q"+str(bits)).read_bytes()==exact,(width,g,bits)
                run(bits,exact)
                assert store.read_bytes()==expanded,(width,g,bits)
                nq+=width*len(values)
    valid=integers([[1.,0.,-1.,3.,4.]],4,3)[0]
    bad=[(4,valid[:i]) for i in range(len(valid))]
    bad.extend([(4,valid+b"!"),(4,b"BAD!"+valid[4:]),(8,valid),(9,valid),
                (4,valid[:20]+struct.pack("<f",float("nan"))+valid[24:]),
                (4,valid[:24]+b"\x88"+valid[25:]),(4,valid[:25]+b"\xf0"+valid[26:]),
                (4,valid[:12]+struct.pack("<I",0xffffffff)+valid[16:]),
                (4,valid[:16]+struct.pack("<I",0)+valid[20:]),
                (3,header(3,[1,2])+struct.pack("<ff",0.,float("inf")))])
    for op,packet in bad:
        run(op,packet,fail=True)
    for group in (0,-1,4097,2**50):
        run(3,original,group,True)
    print(mode,"PASS",n,"FP32 patterns per format, 2 x 65536 decode,",nq,
          "quantized values,",len(bad)+4,"invalid packets and groups,",hashlib.sha256(half+bf).hexdigest())


if __name__=="__main__":
    examples=source()
    modes=sys.argv[1:] or ["debug","cpu"]
    with tempfile.TemporaryDirectory() as name:
        d=Path(name)
        for mode in modes:
            check(mode,d,examples)
        for i,expr in enumerate(["pack_f16(1)","quantize_i8(ones(2))","pack_bf16(f64([1,2]))",
                                 "unpack_f16(bytes(''),0)","dequantize_i8(bytes(''),int_arg(1,2))",
                                 "qlinear_i4(ones(1),[1])"]):
            p=d/("bad%d.fplus"%i)
            p.write_text("print("+expr+")\n")
            reject=sp.run([FPP,"check",p],capture_output=True)
            assert reject.returncode>0 and b"[FPP" in reject.stderr,(expr,reject)
        print("PASS 6 rejected calls")
