"""Exercise policy admission, plan reuse and end-to-end device equivalence."""
from pathlib import Path
import argparse
import json
import os
import subprocess as sp
import tempfile
import shutil
import hashlib

HERE=Path(__file__).resolve().parent


def check(built,data,weights):
    ref=Path(str(weights)+".classes").read_text()
    assert len(ref)==10000 and hashlib.sha256(weights.read_bytes()).hexdigest()==json.loads(
        (built/"ml1024/layout.json").read_text())["checkpoint_sha256"]
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        def run(g=-1,a=0,stage=67108864,move=67108864,cap=0,temperature=0,guard=50,expect=True,repeat=8):
            cmd=[built/"classify",built/"ml1024",data,str(g),str(a),str(repeat),"1",str(guard),
                 "0","0","0",str(stage),str(move),str(cap),str(temperature)]
            p=sp.run(cmd,env={**os.environ,"FPP_CACHE_DIR":tmp},capture_output=True,
                     text=True,timeout=25)
            if not expect:
                if p.returncode<=0 or ("assertion" not in p.stderr and "No validated plan" not in p.stdout):
                    raise ValueError((cmd,p.returncode,p.stderr))
                return None
            if p.returncode:
                raise RuntimeError(p.stderr)
            fields={line.split()[0]:line.split()[1:] for line in p.stdout.splitlines()}
            if ref!=fields["classes"][0]:
                raise AssertionError(("wrong classes",g,a))
            used=list(map(int,fields["measured"]))
            return (used[1],used[2]),"cached"in fields,int(fields.get("selection",["0"])[0])

        plan,hit,cold=run()
        assert not hit
        files=list(folder.glob("*.plan"))
        assert len(files)==1
        saved=files[0]
        second,hit,warm=run()
        assert hit and plan==second
        print("cache hit PASS",plan,"cold_ns",cold,"warm_ns",warm)
        raw=saved.read_bytes()
        assert len(raw)==160
        for damage in [raw[:90],raw+b"!",raw[:80]+bytes([raw[80]^1])+raw[81:]]:
            saved.write_bytes(damage)
            assert not run()[1] and run()[1]
        assert not run(guard=10)[1]
        assert run(stage=0)[0]==(0,0)
        assert run(move=0)[0]==(0,0)
        assert run(temperature=3)[0]==(0,0)
        g,a=run(temperature=2)[0]
        assert (g,a) in ((0,0),(10000,0),(0,10000))
        assert run(cap=1,expect=False) is None
        for g,a in ((1,0),(10016,0),(6000,4001),(0,-8)):
            assert run(g,a,expect=False) is None
        print("PASS expired/corrupt plan, threshold, staging, transfers, two thermal limits, five errors")
        for g,a in ((0,0),(0,10000),(10000,0),(5120,1024),(4096,2048),(7680,512)):
            for guard in (-1,50):
                assert run(g,a,guard=guard)[0]==(g,a)
        long=folder/("F++ 量測 長目錄 "+"x"*104)/("y"*118)/"tools"
        long.mkdir(parents=True)
        for name in ("classify","libvision.dylib","kernels.metallib"):
            shutil.copy2(built/name,long/name)
        (long/"ml1024").symlink_to((built/"ml1024").resolve(),target_is_directory=True)
        (long/"data").symlink_to(data.resolve(),target_is_directory=True)
        old_built,old_data=built,data
        built,data=long,long/"data"
        run()
        assert run()[1]
        built,data=old_built,old_data
        print("PASS repeated long Unicode paths")
        print("PASS 12 placements, 10000 classifications each and 100352 convolution values per process")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("data",type=Path)
    p.add_argument("model",type=Path)
    p.add_argument("--built",type=Path,default=HERE/"build")
    args=p.parse_args()
    check(args.built,args.data,args.model)
