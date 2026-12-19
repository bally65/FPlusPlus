"""Equal FP32 graph, warmup, order, updates, validation and timed phases."""
from pathlib import Path
import argparse
import os
import struct
import time
import numpy as np
import torch
from torch import nn
from prepare import TRAIN, VAL, TEST, BATCH, EPOCHS, SHAPES, REPEATS

p=argparse.ArgumentParser()
p.add_argument("root",type=Path)
p.add_argument("trial",type=int)
p.add_argument("--device",choices=("cpu","mps"),default="cpu")
p.add_argument("--threads",type=int,default=4)
p.add_argument("--epochs",type=int,default=EPOCHS)
p.add_argument("--batch",type=int,default=BATCH)
p.add_argument("--packed",action="store_true")
p.add_argument("--fused",action="store_true")
p.add_argument("--foreach",action="store_true")
p.add_argument("--compiled",action="store_true")
p.add_argument("--snapshot",type=Path)
args=p.parse_args()
if not 1<=args.epochs<=EPOCHS or args.batch<=0 or 5000%args.batch or args.threads<1:
    raise ValueError("invalid experiment")
device=args.device
torch.set_num_threads(args.threads)
torch.set_num_interop_threads(1)
torch.set_float32_matmul_precision("highest")
torch.manual_seed(1234)
if device=="mps" and not torch.backends.mps.is_available():
    raise RuntimeError("no Metal Performance Shaders")
trial=args.root/str(args.trial)
batch=args.batch
X=torch.from_numpy(np.fromfile(args.root/"images",dtype=np.uint8).reshape(-1,784))
Y=torch.from_numpy(np.fromfile(args.root/"labels",dtype=np.uint8))
X=X.to(device) if args.packed else (X.float()*(1.0/255.0)).to(device)
Y=Y.long().to(device)
idx=torch.from_numpy(np.fromfile(trial/"order",dtype="<u4").astype(np.int64)).to(device)
assert idx.numel()==TRAIN*EPOCHS+VAL+TEST
assert X.shape==torch.Size((70000,784)) and len(Y)==70000
model=nn.Sequential(nn.Linear(784,128),nn.ReLU(),nn.Linear(128,64),nn.ReLU(),nn.Linear(64,10))
linears=[model[0],model[2],model[4]]
with torch.no_grad():
    for i,layer in enumerate(linears,1):
        data=(trial/f"w{i}").read_bytes()
        magic,kind,flags,rank,g,n,m=struct.unpack("<4sBBHIII",data[:20])
        assert (magic,kind,flags,rank,g)==(b"FPT1",3,0,2,0)
        assert (n,m)==(SHAPES[i-1],SHAPES[i])
        w=np.frombuffer(data[20:],dtype="<f4").reshape(n,m)
        layer.weight.copy_(torch.from_numpy(w.T.copy()))
        layer.bias.zero_()
model.to(device)
if args.compiled:
    model=torch.compile(model,fullgraph=True)
loss_fn=nn.CrossEntropyLoss()
optimizer=torch.optim.SGD(model.parameters(),lr=.05,momentum=.9,weight_decay=.0001,
                          foreach=args.foreach,fused=args.fused)


def sync():
    if device=="mps":
        torch.mps.synchronize()


def group(start):
    indices=idx[start:start+batch]
    x=X.index_select(0,indices)
    if args.packed:
        x=x.float()*(1.0/255.0)
    return x,Y.index_select(0,indices)


@torch.inference_mode()
def score(start,count):
    losses=[]
    hits=[]
    for j in range(0,count,batch):
        x,y=group(start+j)
        out=model(x)
        losses.append(loss_fn(out,y))
        hits.append((out.argmax(1)==y).sum())
    sync()
    return sum(t.item() for t in losses)/len(losses),sum(v.item() for v in hits)


for offset in range(0,4*batch,batch):
    x,y=group(offset)
    optimizer.zero_grad(set_to_none=True)
    cost=loss_fn(model(x),y)
    cost.backward()
sync()
print("initial",cost.item(),0)
elapsed=0.
for epoch in range(args.epochs):
    optimizer.param_groups[0]["lr"]=.015 if epoch>=6 else .05
    sync()
    start=time.perf_counter()
    for j in range(0,TRAIN,batch):
        x,y=group(TRAIN*epoch+j)
        optimizer.zero_grad(set_to_none=True)
        cost=loss_fn(model(x),y)
        cost.backward()
        optimizer.step()
    sync()
    delta=time.perf_counter()-start
    elapsed+=delta
    model.eval()
    print("epoch",epoch+1,delta,*score(EPOCHS*TRAIN,VAL))
    model.train()
print("train",args.epochs*TRAIN//batch,elapsed)
model.eval()
if args.snapshot:
    np.savez(args.snapshot,**{name:value.detach().cpu().numpy()
                              for name,value in model.named_parameters()})
if args.epochs==EPOCHS:
    print("test",*score(EPOCHS*TRAIN+VAL,TEST))
    with torch.inference_mode():
        sync()
        start=time.perf_counter()
        for _ in range(REPEATS):
            for j in range(0,TEST,batch):
                x,y=group(EPOCHS*TRAIN+VAL+j)
                logits=model(x)
        sync()
        delta=time.perf_counter()-start
    print("infer",TEST*REPEATS,delta,logits[0,0].item())

    if args.snapshot:
        with torch.inference_mode():
            pred=torch.cat([model(group(EPOCHS*TRAIN+VAL+j)[0]).argmax(1) for j in range(0,TEST,batch)])
            (pred.cpu().numpy().astype(np.uint8)+48).tofile(str(args.snapshot)+".classes")
