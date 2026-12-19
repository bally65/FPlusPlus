#!/usr/bin/env python3
"""Drive the actual REPL, changing external input between successful transactions."""
import csv
import os
from pathlib import Path
import selectors
import subprocess
import sys
import tempfile
import time

root = Path(__file__).resolve().parents[4]
out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["trial","probe","ms","ok"])

def exercise(work, trial):
    src = work / "輸入.txt"
    src.write_text("first α")
    output = work / "state.txt"
    with (work/"errors").open("wb") as err:
        env = dict(os.environ)
        env.pop("FPLUS_PROMPT",None)
        proc = subprocess.Popen([root/"fpp","repl"], cwd=work, env=env,
                                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,bufsize=0)
        wait = selectors.DefaultSelector()
        wait.register(proc.stdout,selectors.EVENT_READ)
        def issue(commands, label, expected):
            began=time.perf_counter_ns()
            proc.stdin.write((commands+"\n").encode("utf-8"))
            if not wait.select(30):
                raise RuntimeError("session timeout in "+label)
            line=proc.stdout.readline().decode().strip()
            ms=(time.perf_counter_ns()-began)/1e6
            good = line==expected if isinstance(expected,str) else bool(line)and float(line)==expected
            out.writerow([trial,label,f"{ms:.3f}",int(good)])
            sys.stdout.flush()
            if not good:raise AssertionError((label,line,expected,(work/"errors").read_text()[-900:]))
        try:
            issue(':vars',"empty_vars","(empty)")
            issue(':type read_text("missing.txt")',"type_without_side_effect","str")
            issue('saved = read_text("輸入.txt")\nsaved',"read+display","first α")
            src.write_text("second β")
            issue("saved","read_snapshot","first α")
            issue('read_text("輸入.txt")',"fresh_read","second β")
            issue('number = i64(0)\nif 1:\n    write_text("state.txt", saved)\n    number = i64(9)\n\nnumber',"block+display",9)
            issue("number+1","arithmetic",10)
            issue('state = list[str]()\nstate.append(saved)\nstate[0]',"list+display","first α")
            issue('state.append("extra")\nlen(state)',"append+display",2)
            issue(':undo\nlen(state)',"undo_list",1)
            issue('state.append(1)\nlen(state)',"type_failure+recover",1)
            issue('number = i64(9223372036854775807) + 1\nnumber',"runtime_failure+recover",9)
            issue('grid = reshape(arange(24),2,2,2,3)\ngrid[1,1,1,2]',"tensor+display",23)
            issue("number+1","mixed_arithmetic",10)
            issue(":type grid","tensor_type","f32[2,2,2,3]")
            issue('from json import json_parse\ndoc = json_parse(\'{"x":[1,2,"台"]}\')\ndoc.values["/x/2"]',
                  "struct+import+display","台")
            issue('doc.values["/x/0"]',"struct_snapshot","1")
            issue("number+2","after_records",11)
            issue(':reset\nsum(arange(4))',"reset",6)
            proc.stdin.write(b":q\n")
            proc.stdin.close()
            if proc.wait(timeout=15)!=0:raise RuntimeError("REPL exited unsuccessfully")
            diagnostic=(work/"errors").read_text()
            if "integer overflow" not in diagnostic or "incompatible types" not in diagnostic:
                raise AssertionError(diagnostic[:2000])
            if "choose a new filename" in diagnostic:raise RuntimeError("side effect replayed")
            if output.read_text()!="first α":raise ValueError("wrong file contents")
        finally:
            wait.close()
            if proc.poll() is None:
                proc.kill()
                proc.wait()

for trial in range(1,1+int(sys.argv[1] if len(sys.argv)>1 else 1)):
    with tempfile.TemporaryDirectory(prefix="fpp-session-") as d:
        exercise(Path(d),trial)
