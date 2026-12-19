"""Independent FP64 finite differences and optimizer replay, no framework."""
from pathlib import Path
import math
import struct
import subprocess as sp
import sys
import tempfile
import zlib

HERE=Path(__file__).resolve().parent
FPP=HERE.parents[1]/"fpp"
INIT=[0.5,-.25,.75,1.,-.7,.1,.25,-.3,.9,-.5,.7,.6,.1,-.2,.3]


def loss(theta):
    score=0
    for i in range(3):
        x,y=theta[2*i:2*i+2]
        logits=[]
        for j in range(3):
            z=x*theta[6+j]+y*theta[9+j]+theta[12+j]
            sig=1/(1+math.exp(-z))
            logits.append(math.tanh(z)**2+max(z,0)+z*sig+sig)
        score+=math.log(sum(math.exp(t) for t in logits))-logits[i]
    return score/3


def differentiate(theta):
    out=[]
    for i in range(len(theta)):
        lo,hi=theta[:],theta[:]
        lo[i]-=1e-5
        hi[i]+=1e-5
        out.append((loss(hi)-loss(lo))/2e-5)
    return out


def optimizer(kind):
    theta=INIT[:]
    velocity=[0.]*len(theta)
    moment=[0.]*len(theta)
    for j in range(1,11):
        for i,g in enumerate(differentiate(theta)):
            if kind==1:
                velocity[i]=velocity[i]*.8+g+.01*theta[i]
                theta[i]-=.025*velocity[i]
            else:
                velocity[i]=velocity[i]*.9+.1*g
                moment[i]=moment[i]*.999+.001*g*g
                theta[i]=theta[i]*(1-.01*.01)-.01*(velocity[i]/(1-.9**j))/(math.sqrt(moment[i]/(1-.999**j))+1.e-8)
    return theta


def corrupted(b,j):
    if j==1:
        return b[:20]
    q=bytearray(b)
    if j==2:
        q[len(q)//2]^=0x10
    if j in (3,4,5,6):
        pos,value={3:(24,9),4:(52,0x7fc00000),5:(100,0xbf800000),6:(44,16)}[j]
        struct.pack_into("<I",q,pos,value)
        struct.pack_into("<I",q,len(q)-4,zlib.crc32(q[:-4]))
    if j==7:
        q+=b"longer"
    return q


def parameters(b):
    assert struct.unpack("<I",b[-4:])[0]==zlib.crc32(b[:-4])
    magic,version,n,opt,step=struct.unpack("<4sIIIQ",b[:24])
    assert magic==b"FAD1" and version==1 and step==10
    pos=24
    values=[]
    for _ in range(n):
        op,rows,cols,a,r=struct.unpack_from("<IIIII",b,pos)
        pos+=20
        if op==1:
            assert struct.unpack_from("<Q",b,pos)[0]==step
            count=rows*cols
            values.extend(struct.unpack_from("<%df"%count,b,pos+8))
            pos+=8+12*count
    assert pos==len(b)-4 and len(values)==15
    return values


def test(mode,d):
    flags=["--autodiff","--"+mode] if mode!="portable" else ["--portable-ad"]
    for name in ["lifecycle","tape"]:
        sp.run([FPP,"build",HERE/(name+".fplus"),*flags,"-o",d/name],check=True)
    p=sp.run([d/"lifecycle"],capture_output=True,text=True)
    assert p.returncode==0 and "lifecycle-pass" in p.stdout,(mode,p)
    for i in range(1,16):
        p=sp.run([d/"lifecycle",str(i)],capture_output=True,text=True)
        assert p.returncode>0 and "F++ autodiff" in p.stderr,(i,p)
    for kind in (1,2):
        ref=optimizer(kind)
        gradients=differentiate(INIT)
        worst=0
        for trial in range(10):
            path=d/(mode+"-%d-%d"%(kind,trial))
            if trial:
                Path(str(path)+".bad").write_bytes(corrupted(archive,1+(trial-1)%7))
            p=sp.run([d/"tape",str(kind),path],text=True,capture_output=True)
            if p.returncode:
                raise RuntimeError((mode,kind,trial,p.stderr,p.stdout))
            lines=p.stdout.strip().splitlines()
            assert lines[-1].startswith("replay-pass"),lines
            assert abs(float(lines[0].split()[1])-loss(INIT))<1e-6
            got=[float(line.split()[-1]) for line in lines[1:-1]]
            assert len(got)==len(gradients)
            diff=max(abs(u-v) for u,v in zip(got,gradients))
            assert diff<1.e-6,(diff,got)
            archive=path.read_bytes()
            stored=parameters(Path(str(path)+".full").read_bytes())
            error=max(abs(x-y) for x,y in zip(stored,ref))
            assert error<2.e-6,(kind,error,stored,ref)
            worst=max(worst,error)
        print(mode,["SGD","AdamW"][kind-1],"10 replays, 9 damaged files, 15 partials",
              "grad_max_abs=%.3g weights_max_abs=%.3g"%(diff,worst))
    print(mode,"PASS 15 rejected cases, expiry, branch-local steps and shape checks")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as temp:
        for m in sys.argv[1:] or ["debug","cpu","portable"]:
            test(m,Path(temp))
