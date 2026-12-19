"""Execute the public preview examples verbatim, in a clean directory."""
from pathlib import Path
import argparse
import os
import re
import subprocess as sp
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[4]
EXAMPLES=[
    ("compiler/fxx/LANGUAGE.md","## Strings, iteration and JSON access",["north","south"]),
    ("compiler/fxx/LANGUAGE.zh-TW.md","## 文字欄位、走訪與 JSON",["台北","台南"]),
    ("compiler/fxx/LANGUAGE.md","## Axis selection and summation order",None),
    ("compiler/fxx/LANGUAGE.zh-TW.md","## 按軸歸約與加總順序",None),
    ("docs/runtime.md","## 借用範圍與自動清理",[]),
]


def check(tmp):
    for i,(relative,section,expected) in enumerate(EXAMPLES):
        text=(ROOT/relative).read_text()
        tail=text.split(section+"\n",1)[1].split("\n## ",1)[0]
        programs=re.findall(r"```python\n(.*?)\n```",tail,re.S)
        if len(programs)!=1:raise ValueError((relative,section,"wanted one example"))
        file=tmp/f"example{i}.fplus"
        file.write_text(programs[0]+"\n")
        flags=["--system"] if relative.startswith("docs/") else ["--deny-unsafe"]
        reply=sp.run([ROOT/"fpp","run",file,"--cpu",*flags],cwd=tmp,timeout=180,capture_output=True,text=True)
        if reply.returncode:raise RuntimeError((relative,section,reply.stderr))
        words=reply.stdout.split()
        if expected is None:
            if list(map(float,words))!=[0,0,0,45]:raise ValueError((relative,words))
        elif expected:
            if words!=["0",expected[0],"2","1",expected[1],"1"]:raise ValueError((relative,words))
        elif words:
            raise ValueError((relative,words))
        print("PASS",relative,section[3:],flush=True)


def observations(tmp, mode):
    app = ROOT / "examples/observations.fplus"
    checker = ROOT / "compiler/fxx/tests/platform/inspect_observations.fplus"
    exe = tmp / ("read_" + mode)
    data = tmp / "measurements.txt"
    flags = ["--"+mode, "--deny-unsafe"]
    result = sp.run([ROOT/"fpp", "run", app, *flags, "--", ROOT/"examples/observations.json"],
                    cwd=tmp, capture_output=True, check=True, timeout=180)
    sp.run([ROOT/"fpp", "build", checker, *flags, "-o", exe], cwd=tmp, check=True, timeout=180)
    raw = result.stdout.decode("utf-8").replace("\r\n","\n")
    fields = raw.split()
    if len(fields) != 28:
        raise ValueError("unexpected observation format")
    def check_output(text, accepted):
        data.write_bytes(text.encode("utf-8"))
        run = sp.run([exe,data], cwd=tmp, capture_output=True, timeout=15)
        if accepted:
            if run.returncode or b"PASS UTF-8 names" not in run.stdout:
                raise ValueError((mode,run.stdout,run.stderr))
        elif run.returncode <= 0 or b"PASS UTF-8 names" in run.stdout:
            raise ValueError((mode,"expected controlled rejection",run.returncode,run.stdout))
    check_output(raw,True)
    check_output(raw.replace("\n","\r\n"),True)
    for i,value in [(1,"東站"),(4,"北站"),(5,"3"),(9,"8.25"),(16,"14"),(21,"9007199254740992"),
                    (24,"9007199254740995"),(27,"9007199254740998")]:
        changed = fields.copy()
        changed[i] = value
        check_output(" ".join(changed),False)
    print("PASS",mode,"observations with LF and CRLF, eight corruptions rejected",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--m5",action="store_true")
    args=parser.parse_args()
    with TemporaryDirectory(prefix="Fpp docs ")as directory:
        work=Path(directory)
        check(work)
        observations(work,"cpu")
        if args.m5:
            observations(work,"llvm")
