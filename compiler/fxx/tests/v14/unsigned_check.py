#!/usr/bin/env python3
"""Cross-check every integer result using Python unbounded arithmetic."""
import csv,random,sys,subprocess as sp,tempfile,hashlib
from pathlib import Path
p=Path(__file__).resolve().parent
fpp=p.parents[3]/'fpp'

def fixtures(d,w,n):
    mask=(1<<w)-1
    rng=random.Random((w<<17)+773)
    def edge():
        if rng.randrange(5):return rng.getrandbits(w)
        return rng.choice([0,mask,1<<(w-1),mask//2,1,2,3,5])
    def halves(x):return [x>>32,x&4294967295]
    expected=[]
    inputs=d/f"data{w}.csv"
    with inputs.open("w")as fp:
        writer=csv.writer(fp)
        for j in range(n):
            x,y,s=edge(),max(1,edge()),rng.randrange(w)
            a,b=sorted([edge(),edge()])
            c=max(1,edge())
            e=rng.randint(0,mask//c)
            writer.writerow([*halves(x),*halves(y),s,*halves(a),*halves(b),*halves(c),*halves(e)])
            expected.append((x,y,x//y,x%y,x&y,x|y,x^y,mask^x,x.bit_count(),(x<<s)&mask,x>>s,
                             min(x,y),max(x,y),b-a,a+(b-a),c*e))
    def expr(name,col):return f'    {name}=u{w}(shl(u64(t[i,{col}]),32)+u64(t[i,{col+1}]))\n'
    prog='t = csv64(1)\nfor i in range(len(t)):\n'
    for k,col in zip('xyabce',[0,2,5,7,9,11]):prog+=expr(k,col)
    prog+=f"""    s=i64(t[i,4])
    values = str(x)+" "+str(y)+" "+str(x//y)+" "+str(x%y)+" "+str(bit_and(x,y))+" "+str(bit_or(x,y))+" "+str(bit_xor(x,y))
    values = values+" "+str(bit_not(x))+" "+str(popcount(x))+" "+str(shl(x,s))+" "+str(shr(x,s))
    print(values+" "+str(min(x,y))+" "+str(max(x,y))+" "+str(b-a)+" "+str(a+(b-a))+" "+str(c*e))
"""
    src=d/f"test{w}.fplus";src.write_text(prog)
    return src,inputs,expected

def reject(d,mode):
    exe=d/"errors"
    sp.run([fpp,"build",p/"unsigned_errors.fplus","--"+mode,"-o",exe],check=True)
    failures=['overflow']*5+['fractional','division by zero','shift count','overflow','overflow','overflow','overflow','overflow']+['overflow']*3
    for k,msg in enumerate(failures,1):
        proc=sp.run([exe,str(k)],capture_output=True,text=True)
        assert proc.returncode and msg in proc.stderr,(k,msg,proc)
    for x in ["-1","18446744073709551616","9"*1000,"0,1","0x08","1 0","NaN","+"]:
        proc=sp.run([exe,"0",x],capture_output=True,text=True)
        assert proc.returncode,(mode,x,proc)
    print(mode,"24 unsigned errors diagnosed",flush=True)

def main(d):
    for k,op in enumerate(("u64(-1)","u32(4294967296)","i8(u64(255))","u64(18446744073709551616)","i8(1)+u8(1)")):
        path=d/f"error{k}.fplus"
        path.write_text(f"print({op})\n")
        r=sp.run([fpp,"check",path],capture_output=True,text=True)
        assert r.returncode and ("overflow" in r.stderr or "explicit conversion" in r.stderr)
    samples=[fixtures(d,w,2048)for w in (8,16,32,64)]
    for mode in sys.argv[1:] or ["debug","cpu","llvm"]:
        reject(d,mode)
        sp.run([fpp,"run",p/"unsigned.fplus","--"+mode],check=True)
        h=hashlib.sha256()
        for src,file,expected in samples:
            raw=sp.check_output([fpp,"run",src,"--"+mode,"--",file])
            actual=[tuple(map(int,line.split())) for line in raw.splitlines()]
            assert len(actual)==len(expected)
            for i,(got,want) in enumerate(zip(actual,expected)):
                assert got==want,(mode,src,i,got,want)
            h.update(raw)
        print(mode,"131072 unsigned results",h.hexdigest(),flush=True)
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as path: main(Path(path))
