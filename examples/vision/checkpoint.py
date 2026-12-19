"""Read a local FAD1 training checkpoint independently and replay on PyTorch."""
from pathlib import Path
import argparse
import struct
import zlib
import numpy as np


def unpack(path):
    raw=Path(path).read_bytes()
    if len(raw)<28 or struct.unpack("<I",raw[-4:])[0]!=zlib.crc32(raw[:-4]):
        raise ValueError("bad FAD1 checksum")
    magic,version,nodes,opt,steps=struct.unpack_from("<4sIIIQ",raw)
    if (magic,version)!=(b"FAD1",1) or nodes>65536 or opt>2:
        raise ValueError("FAD1 header")
    p=24
    params=[]
    for i in range(nodes):
        op,n,m,left,right=struct.unpack_from("<IIIII",raw,p)
        if n<1 or m<1 or n*m>268435456 or max(left,right)>i:
            raise ValueError("FAD1 graph")
        p+=20
        if op==1:
            if struct.unpack_from("<Q",raw,p)[0]>steps:
                raise ValueError("future optimizer step")
            p+=8
            matrices=np.frombuffer(raw,offset=p,count=n*m*3,dtype="<f4").reshape(3,n,m)
            if not np.isfinite(matrices).all() or np.min(matrices[2])<0:
                raise ValueError("invalid optimizer state")
            params.append(matrices[0].copy())
            p+=n*m*12
    if p!=len(raw)-4:
        raise ValueError("wrong packet length")
    return params,steps


def replay(checkpoint,root):
    import torch
    torch.set_num_threads(1)
    params,steps=unpack(checkpoint)
    if len(params)!=6 or steps!=1760:
        raise ValueError("expected the eight-epoch example, batch 250")
    x=torch.from_numpy(np.fromfile(Path(root)/"images",dtype=np.uint8).reshape(-1,784)[60000:])
    logits=x.float()*(1./255.)
    with torch.inference_mode():
        for i in range(3):
            logits=logits@torch.from_numpy(params[i])+torch.from_numpy(params[i+3])
            if i!=2:
                logits=torch.relu(logits)
    expected=np.fromfile(str(checkpoint)+".classes",dtype=np.uint8)-48
    if expected.shape!=(10000,) or expected.max()>9:
        raise ValueError("invalid class output")
    got=logits.argmax(1).numpy()
    return int((expected!=got).sum())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("inputs",type=Path,nargs="+")
    a=p.parse_args()
    total=0
    for file in a.inputs:
        missed=replay(file,a.root)
        print(file.name,"class differences",missed,"of 10000")
        total+=missed
    if total:
        raise SystemExit(1)
