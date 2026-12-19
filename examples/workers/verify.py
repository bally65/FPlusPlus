#!/usr/bin/env python3
from pathlib import Path
import subprocess as sp,csv,tempfile,json,hashlib,random,sys,os,time
here=Path(__file__).resolve().parent
root=here.parents[1]
output=Path(sys.argv[1])
with tempfile.TemporaryDirectory() as folder,output.open("x") as out:
    writer=csv.writer(out,lineterminator="\n")
    writer.writerow(["backend","trial","workers","files","bytes","wall_ms","output_sha256"])
    d=Path(folder)
    source=d/"資料 測試";source.mkdir()
    empty=d/'empty';empty.mkdir()
    rng=random.Random(121922)
    (source/"subdir").mkdir()
    (source/"subdir"/"nested.txt").write_text("excluded\n")
    (source/"link").symlink_to(source/"subdir"/"nested.txt")
    for i,size in enumerate([0,1,2,9,511,4095,65535,65536,65537,131073,1_048_577]+[rng.randrange(15045)for _ in range(72)]):
        path=source/f"樣本 {i:03} 🌿.dat"
        path.write_bytes(rng.randbytes(size))
    (source/'multi\n"line".txt').write_text('first\nsecond\n')
    (source/'空.txt').write_text('')
    (source/'lone tab\tname').write_bytes(b"\x00\n\x00")
    expected=[]
    for file in sorted(source.iterdir()):
        if not file.is_file() or file.is_symlink():continue
        payload=file.read_bytes()
        lf=payload.count(b'\n')
        expected.append(dict(file=file.name,bytes=len(payload),newlines=lf,records=lf+int(bool(payload)and payload[-1]!=10),
                             zero_bytes=payload.count(0)))
    total=sum(r['bytes']for r in expected)
    canonical=None
    for mode in sys.argv[2:] or ["debug","cpu","llvm","incremental","lto"]:
        app=d/mode
        sp.run([root/'fpp','build',here/'main.fplus','--system','--'+mode,'-o',app],check=True)
        dst=d/(mode+"-zero.jsonl")
        sp.run([app,empty,"4",dst],check=True,capture_output=True)
        assert dst.read_bytes()==b""
        for i,w in enumerate([1,2,4,8,16,32,8,4,2,1],1):
            path=d/(mode+str(i)+".jsonl")
            start=time.perf_counter_ns()
            begun=sp.run([app,source,str(w),path],capture_output=True,text=True,timeout=90)
            ms=(time.perf_counter_ns()-start)/1.e6
            assert begun.returncode==0,(mode,begun.stderr[-550:])
            raw=path.read_bytes()
            if canonical is None:canonical=raw
            assert raw==canonical
            assert [json.loads(line)for line in raw.split(b"\n") if line]==expected
            writer.writerow([mode,i,w,len(expected),total,round(ms,3),hashlib.sha256(raw).hexdigest()])
            out.flush()
        bad=sp.run([app,source,"4",path],capture_output=True,text=True,timeout=90)
        assert bad.returncode and path.read_bytes()==canonical
        print(mode,"PASS",len(expected),"files",total,"bytes, 1..32 workers, 10 comparisons, empty directory and no overwrite",flush=True)
