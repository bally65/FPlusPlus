"""Check MNIST IDX and prepare identical FP32 initial weights and sample order."""
from pathlib import Path
import argparse
import gzip
import hashlib
import json
import os
import struct
import urllib.request
import numpy as np

# Pinned bytes from the same HTTPS mirror used by torchvision.datasets.MNIST.
MIRROR="https://ossci-datasets.s3.amazonaws.com/mnist/"
CHECKS={
    "train-images-idx3-ubyte.gz": "440fcabf73cc546fa21475e81ea370265605f56be210a4024d2ca8f203523609",
    "train-labels-idx1-ubyte.gz": "3552534a0a558bbed6aed32b30c495cca23d567ec52cac8be1a0730e8010255c",
    "t10k-images-idx3-ubyte.gz": "8d422c7b0a1c1c79245a5bcf07fe86e33eeafee792b84584aec276f5a2dbc4e6",
    "t10k-labels-idx1-ubyte.gz": "f7ae60f92e00ec6debd23a6088c31dbd2371eca3ffa0defaefb259924204aec6",
}
TRAIN,VAL,TEST=55000,5000,10000
SHAPES=[784,128,64,10]
BATCH=250
EPOCHS=8
REPEATS=10


def digest(b):
    return hashlib.sha256(b).hexdigest()


def read(root,filename,download):
    p=root/filename
    if not p.exists() and download:
        root.mkdir(parents=True,exist_ok=True)
        with urllib.request.urlopen(MIRROR+filename,timeout=60) as response:
            if not response.url.startswith("https://"):
                raise ValueError("HTTPS required")
            data=response.read(12_000_000)
        if digest(data)!=CHECKS[filename]:
            raise ValueError("wrong MNIST digest")
        with p.open("xb") as f:
            f.write(data)
    data=p.read_bytes()
    if digest(data)!=CHECKS[filename]:
        raise ValueError(f"invalid digest for {filename}")
    buf=gzip.decompress(data)
    n=60000 if filename.startswith("train") else TEST
    if "images" in filename:
        assert struct.unpack(">4I",buf[:16])==(2051,n,28,28) and len(buf)==16+n*784
        return buf[16:]
    assert struct.unpack(">2I",buf[:8])==(2049,n) and len(buf)==8+n and max(buf[8:])<10
    return buf[8:]


def save(path,payload):
    with path.open("xb") as f:
        f.write(payload)
    return digest(payload)


def weights(matrix):
    return struct.pack("<4sBBHIII",b"FPT1",3,0,2,0,*matrix.shape)+matrix.astype("<f4").tobytes()


def prepare(root,out,trials,download=False,shapes=SHAPES):
    raw={name:read(root,name,download) for name in CHECKS}
    out.mkdir(parents=True,exist_ok=False)
    images=b"".join(v for name,v in raw.items() if "images" in name)
    labels=b"".join(v for name,v in raw.items() if "labels" in name)
    hashes={"images":save(out/"images",images),"labels":save(out/"labels",labels)}
    for trial in range(trials+1):
        # 0 is reserved for tuning, excluded from all final comparisons.
        rng=np.random.default_rng(53589+trial)
        folder=out/str(trial)
        folder.mkdir()
        for i,(n,m) in enumerate(zip(shapes,shapes[1:]),1):
            bound=np.sqrt(6.0/(n+m))
            matrix=rng.uniform(-bound,bound,(n,m))
            hashes[f"{trial}/w{i}"]=save(folder/f"w{i}",weights(matrix))
        order=np.concatenate([rng.permutation(TRAIN) for _ in range(EPOCHS)]+
                             [np.arange(TRAIN,TRAIN+VAL+TEST)])
        hashes[f"{trial}/order"]=save(folder/"order",order.astype("<u4").tobytes())
    save(out/"digests.json",(json.dumps(hashes,indent=2)+"\n").encode())
    print("verified MNIST",TRAIN,VAL,TEST,"images with",trials,"paired trials")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("raw",type=Path)
    p.add_argument("prepared",type=Path)
    p.add_argument("--download",action="store_true")
    p.add_argument("--wide",action="store_true",help="use 512 and 256 hidden features for the placement study")
    p.add_argument("--trials",type=int,default=10)
    a=p.parse_args()
    if not 1<=a.trials<=100:
        p.error("trials must be in 1..100")
    prepare(a.raw,a.prepared,a.trials,a.download,[784,512,256,10] if a.wide else SHAPES)
