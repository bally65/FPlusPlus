"""Property tests against Python Unicode semantics and both interactive paths."""
from pathlib import Path
from collections import Counter
import os
import random
import subprocess as sp
import sys
import tempfile

HERE=Path(__file__).resolve().parent
FPP=HERE.parents[3]/"fpp"
PROGRAM='''path=text_arg(1)
s=read_text(path)
a=read_lines(path)
b=s.split()
c=s.split("::")
assert join(c,"::")==s
assert len(a)==len(s.splitlines())
print("lines",len(a),hex(bytes("~".join(a))))
print("words",len(b),hex(bytes("~".join(b))))
print("fields",len(c),hex(bytes("~".join(c))))
print("strip",len(s.strip()),hex(bytes(strip(s))))
t=counts(b)
for key in t:
    print("frequency",t.get(key,i64(-1)),hex(bytes(key)))
'''
CASES=[""," ","::",":::::"," x :: a ::","\r","\r\n","a\r\nb\r\n","甲\u3000乙","e\u0301\u2028é",
       "h\x00i","✈️\t🧪 \r\n","::a::::b::"]
def encode(s):return s.encode().hex()
def expected(s):
    texts=[("lines",s.splitlines()),("words",s.split()),("fields",s.split("::"))]
    parts=[]
    for label,items in texts:parts.extend([label,str(len(items)),encode("~".join(items))])
    parts.extend(["strip",str(len(s.strip())),encode(s.strip())])
    for token,n in Counter(s.split()).items():
        parts.extend(["frequency",str(n),encode(token)])
    return [p for p in parts if p]


def check(work,full):
    r=random.Random(684542)
    alphabet=" \n\t\r\x0b\x0c\x00\x1c\x1d\x1e\x1f\x85\xa0\u2001\u2009\u2028\u2029\u202f\u205f\u3000::Abc𐍈🍎水e\u0301"
    data=CASES+["".join(r.choices(alphabet,k=r.randint(5,120)))for _ in range(87)]
    methods=["debug","cpu"]+(["llvm","incremental","lto"]if full else [])
    main=work/"strings.fplus"
    main.write_text(PROGRAM)
    file=work/"文字 input.txt"
    for mode in methods:
        exe=work/mode
        sp.run([FPP,"build",main,"--"+mode,"-o",exe],check=True,timeout=180)
        for i,s in enumerate(data):
            file.write_bytes(s.encode())
            result=sp.run([exe,file],text=True,capture_output=True,timeout=15)
            want=expected(s)
            actual=result.stdout.lower().split()
            if result.returncode or want!=actual:
                raise ValueError((mode,i,repr(s),want[:18],actual[:18],result.stderr[-650:]))
        for sample in ["fields","document"]:
            args=[] if sample=="fields" else ["--",work/(mode+".json")]
            sp.run([FPP,"run",HERE/(sample+".fplus"),"--"+mode,*args],check=True,timeout=180,capture_output=True)
        print("PASS",mode,len(data),"UTF-8 inputs, JSON Pointer, enumerate and defaults",flush=True)
    for i,code in enumerate(['print("a".split(""))','print(len("a".split("")))','print(join(list[i64](),","))',
                              'for k,k in enumerate("x"):\n    print(k)','print(strip(4))',
                              'a=dict[str,str]()\nprint(a.get(4,"x"))','t=list[str]()\nprint(t.get("a",2))',
                              'for x,y in "xx":\n    print(x)','a=dict[str,i64]()\nprint(a.get("a","x"))']):
        main.write_text(code+"\n")
        result=sp.run([FPP,"run",main,"--debug"],capture_output=True,text=True,timeout=120)
        if result.returncode<=0 or "Fortran runtime error" in result.stderr:
            raise ValueError((i,result.returncode,result.stdout,result.stderr[-500:]))
    print("PASS 9 invalid inputs with controlled errors",flush=True)
    transcript='''s="  🍎  茶 茶 🍎  "
w=s.split()
len(w)
join(w,"_")
w[0]
f=counts(w)
f.get("🍎",99)
f.get("no",5)
s.strip()
s.endswith(" ")
s.startswith(" ")
s.split("茶")[1]
:quit
'''
    output=[]
    for mode in ("direct","native"):
        p=sp.run([FPP,"repl"],input=transcript,capture_output=True,text=True,timeout=200,
                 env={**os.environ,"FPP_REPL_ENGINE":mode},cwd=work)
        if p.returncode or p.stderr.strip() or len(p.stdout.splitlines())<8:
            raise ValueError((mode,p.returncode,p.stdout,p.stderr[-1150:]))
        output.append(p.stdout)
    assert output[0]==output[1],output
    print("PASS identical native and direct REPL output",flush=True)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="F++ Unicode ")as temp:
        check(Path(temp),"--m5" in sys.argv)
