"""Paced CPU prediction, using exactly the F++ training snapshot."""
import ctypes as ct
from pathlib import Path
import sys
import numpy as np
import torch
from torch.nn import functional as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from checkpoint import unpack

root,trial,file,count,period,storage=sys.argv[1:]
root=Path(root)
count,period=int(count),int(period)
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
torch.set_float32_matmul_precision("highest")
lib=ct.CDLL(str(HERE/"build/counters.dylib"))
ticks,energy,until=lib.fpp_uptime_ns,lib.fpp_cpu_nj,lib.fpp_until
ticks.restype=energy.restype=ct.c_int64
until.argtypes=[ct.c_int64]
until.restype=ct.c_int32
params,steps=unpack(file)
assert steps==1760
w1,w2,w3=[torch.from_numpy(p.T.copy()) for p in params[:3]]
b1,b2,b3=[torch.from_numpy(p[0].copy()) for p in params[3:]]
x=torch.from_numpy(np.fromfile(root/"images",dtype=np.uint8).reshape(-1,784))
y=torch.from_numpy(np.fromfile(root/"labels",dtype=np.uint8)).long()
index=torch.from_numpy(np.fromfile(root/trial/"order",dtype="<u4").astype(np.int64))
if storage=="fp32":
    x=x.float()*(1./255.)
else:
    assert storage=="packed"


def sweep():
    total=0
    for j in range(445000,455000,250):
        idx=index[j:j+250]
        image=x.index_select(0,idx)
        if storage=="packed":
            image=image.float().mul_(1./255.)
        labels=y.index_select(0,idx)
        z=F.relu(F.linear(image,w1,b1))
        z=F.relu(F.linear(z,w2,b2))
        logits=F.linear(z,w3,b3)
        total+=(logits.argmax(1)==labels).sum().item()
    return total


with torch.inference_mode():
    for warm in range(10):
        sweep()
    expected=sweep()
    missed=total=0
    before=energy()
    start=ticks()
    for k in range(count):
        correct=sweep()
        assert correct==expected
        total+=correct
        if period:
            rc=until(start+(k+1)*period)
            assert rc>=0
            missed+=rc
    spent=ticks()-start
    cost=energy()-before
    assert before>0 and spent>0 and cost>0
    print("energy",count*10000,total,spent,cost,missed)
