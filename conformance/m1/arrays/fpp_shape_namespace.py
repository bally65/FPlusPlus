"""Test bridge for selected structural Array API calls.

Only the named targets below use F++. NumPy supplies fixture creation, dtype
objects, payload storage, and the upstream test suite's assertion helpers.
F++ emits every shape, filling value and row-major source index.
"""
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess as sp

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
BUILD = Path(os.environ["FPP_ARRAY_TEST_WORK"])
MODE = os.environ["FPP_ARRAY_TEST_MODE"]
__array_api_version__ = "2025.12"


def __getattr__(attr):
    # This is an explicit structural subset, never a general test backend.
    if attr.startswith("__") and attr != "__array_namespace_info__":
        raise AttributeError(attr)
    return getattr(np, attr)


def dimensions(rank, start=1):
    return ",".join(f"int_arg({i})" for i in range(start,start+rank)) or "()"


@lru_cache(None)
def compile_case(op, a, b):
    if not (0<=a<=64 and 0<=b<=64):
        raise ValueError("adapter rank")
    axes = dimensions(a)
    ids = "arange("+axes+")" if a else "zeros(())"
    if op in ("ones","zeros"):
        expr = f"{op}({axes})"
    elif op=="reshape":
        expr = "reshape(arange(int_arg(1))," + dimensions(b,2)+")"
    elif op=="broadcast":
        expr = ids+"+zeros("+dimensions(b,a+1)+")"
    elif op=="matrix_transpose":
        expr = "transpose("+ids+")"
    elif op=="flip":
        slices=",".join("::int_arg("+str(a+j+1)+")" for j in range(a))
        expr=ids+("["+slices+"]" if a else "")
    else:
        raise ValueError(op)
    rank = max(a,b) if op=="broadcast" else b if op=="reshape" else a
    dims = "".join(f",dim(x,{j})" for j in range(rank))
    text=f'x={expr}\nprint(rank(x),size(x){dims})\nprint(x)\n'
    path=BUILD/f"{op}-{a}-{b}.fplus"
    path.write_text(text)
    exe=path.with_suffix("")
    sp.run([ROOT/"fpp","build",path,"--std=m1","--deny-unsafe","--"+MODE,"-o",exe],
           check=True,timeout=180,stdout=sp.DEVNULL)
    return exe,hashlib.sha256(text.encode()).hexdigest()


def call(op, left, right=(), steps=()):
    exe,digest=compile_case(op,len(left),len(right))
    args=[int(v) for v in (*left,*right,*steps)]
    if any(abs(v)>2**24 for v in args):
        raise ValueError("exact FP32 index limit")
    if math.prod(left)>2**24:
        raise ValueError("exact FP32 index limit")
    run=sp.run([exe,*map(str,args)],capture_output=True,text=True,timeout=15)
    rec={"op":op,"input":args,"program":digest,"returncode":run.returncode,
         "stdout":hashlib.sha256(run.stdout.encode()).hexdigest()}
    with (BUILD/"calls.jsonl").open("a") as f:
        f.write(json.dumps(rec,separators=(",",":"))+"\n")
    if run.returncode!=0:
        if run.returncode==1 and "tensor broadcast mismatch" in run.stderr:
            raise ValueError("tensor broadcast mismatch")
        raise RuntimeError((op,args,run.stdout[:80],run.stderr[-320:]))
    head,*body=run.stdout.splitlines()
    rank,sz,*result=map(int,head.split())
    values=np.fromstring(" ".join(body),sep=" ",dtype=np.float64) if sz else np.asarray([],dtype=np.float64)
    if len(result)!=rank or math.prod(result)!=sz or len(values)!=sz:
        raise RuntimeError((op,args,rank,result,sz,len(values)))
    return tuple(result), values


def filled(op, shape, dtype):
    dims,data=call(op,tuple(shape))
    out=data.astype(np.float64 if dtype is None else dtype,copy=False)
    return np.ndarray(dims,dtype=out.dtype,buffer=np.asarray(out))


def ones(shape, *, dtype=None, device=None):
    return filled("ones",shape,dtype)


def zeros(shape, *, dtype=None, device=None):
    return filled("zeros",shape,dtype)


def ones_like(x, *, dtype=None, device=None):
    return filled("ones",x.shape,x.dtype if dtype is None else dtype)


def zeros_like(x, *, dtype=None, device=None):
    return filled("zeros",x.shape,x.dtype if dtype is None else dtype)


def gather(x, pair):
    dims,data=pair
    indices=data.astype(np.intp)
    if (indices!=data).any() or (indices<0).any() or (indices>=x.size).any():
        raise RuntimeError("invalid F++ source index")
    out=x.ravel(order="C")[indices]
    return np.ndarray(dims,dtype=out.dtype,buffer=np.asarray(out))


def reshape(x,shape,*,copy=None):
    dims,ids=call("reshape",(x.size,),tuple(shape))
    if len(ids)!=x.size or any(i!=v for i,v in enumerate(ids)):
        raise RuntimeError("reshape changed element order")
    if copy is False and not x.flags.c_contiguous:
        raise ValueError("noncontiguous no-copy request")
    out=x.copy(order="C") if copy or not x.flags.c_contiguous else x.view()
    return np.ndarray(dims,dtype=out.dtype,buffer=np.asarray(out))


def matrix_transpose(x):
    return gather(x,call("matrix_transpose",x.shape))


def flip(x, *, axis=None):
    axes=range(x.ndim) if axis is None else (axis,) if isinstance(axis,int) else axis
    selected={a % x.ndim for a in axes}
    steps=tuple(-1 if i in selected else 1 for i in range(x.ndim))
    return gather(x,call("flip",x.shape,steps=steps))


def broadcast_shapes(*shapes):
    shape=()
    for other in shapes or ((),):
        shape=call("broadcast",shape,other)[0]
    return shape


def broadcast_to(x,shape):
    out=gather(x,call("broadcast",x.shape,tuple(shape)))
    if out.shape!=tuple(shape):
        raise ValueError("cannot broadcast to target shape")
    return out


def broadcast_arrays(*arrays):
    shape=broadcast_shapes(*(x.shape for x in arrays))
    return tuple(broadcast_to(x,shape) for x in arrays)


def _values(data):
    if data is None:
        return ()
    return tuple(int(x) for x in np.asarray(data).ravel())


@lru_cache(None)
def compile_plan():
    src=Path(__file__).with_name("plan.fplus")
    exe=BUILD/"plan"
    sp.run([ROOT/"fpp","build",src,"--std=m1","--deny-unsafe","--"+MODE,"-o",exe],
           check=True,timeout=180,stdout=sp.DEVNULL)
    return exe,hashlib.sha256(src.read_bytes()).hexdigest()


def plan(name,shape,a=(),b=()):
    exe,digest=compile_plan()
    args=[_values(v) for v in (shape,a,b)]
    result=sp.run([exe,name,*(" ".join(map(str,s))for s in args)],
                  capture_output=True,text=True,timeout=20,check=True)
    failed=result.stdout.startswith("ERROR ")
    with (BUILD/"calls.jsonl").open("a") as f:
        record={"op":name,"input":args,"program":digest,"returncode":result.returncode,
                "stdout":hashlib.sha256(result.stdout.encode()).hexdigest(),"rejected":failed}
        f.write(json.dumps(record,separators=(",",":"))+"\n")
    if failed:
        if "axis out of range" in result.stdout:
            raise IndexError(result.stdout.strip())
        raise ValueError(result.stdout.strip())
    fields=np.fromstring(result.stdout,dtype=np.int64,sep=" ")
    rank,n=map(int,fields[:2])
    dims=tuple(map(int,fields[2:2+rank]))
    if rank!=len(dims) or n!=math.prod(dims) or len(fields)!=2+rank+n:
        raise ValueError("invalid F++ plan")
    return dims,fields[2+rank:]


def expand_dims(x,axis):
    return gather(x,plan("expand_dims",x.shape,axis))


def squeeze(x,axis):
    return gather(x,plan("squeeze",x.shape,axis))


def permute_dims(x,axes):
    return gather(x,plan("permute_dims",x.shape,axes))


def moveaxis(x,source,destination):
    return gather(x,plan("moveaxis",x.shape,source,destination))


def roll(x,shift,*,axis=None):
    return gather(x,plan("roll",x.shape,axis,shift))


def tile(x,repetitions):
    return gather(x,plan("tile",x.shape,repetitions))


def repeat(x,repeats,*,axis=None):
    return gather(x,plan("repeat",x.shape,axis,repeats))


def _payloads(arrays):
    if len(arrays)<1:
        raise ValueError("nonempty sequence required")
    dtype=np.result_type(*(x.dtype for x in arrays))
    raw=np.empty(sum(x.size for x in arrays),dtype=dtype)
    start=0
    for x in arrays:
        raw[start:start+x.size]=x.ravel(order="C")
        start+=x.size
    return raw


def stack(arrays,*,axis=0):
    raw=_payloads(arrays)
    shape=arrays[0].shape
    if any(a.shape!=shape for a in arrays):
        raise ValueError("incompatible input shapes")
    return gather(raw,plan("stack",shape,axis,len(arrays)))


def unstack(x,*,axis=0):
    out=gather(x,plan("unstack",x.shape,axis))
    return tuple(np.asarray(y) for y in out)


def concat(arrays,*,axis=0):
    if len(arrays)<1:
        raise ValueError("nonempty sequence required")
    out=arrays[0]
    if len(arrays)==1:
        return reshape(out,(-1,) if axis is None else out.shape)
    for other in arrays[1:]:
        out=gather(_payloads((out,other)),plan("concat",out.shape,other.shape,axis))
    return out
