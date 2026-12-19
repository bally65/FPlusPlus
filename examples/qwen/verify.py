"""Additional offline BPE, capacity, metadata and pipeline boundary probes."""
from pathlib import Path
import json
import os
import tempfile
import subprocess as sp
import hashlib
os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",TOKENIZERS_PARALLELISM="false")
from transformers import AutoTokenizer
from cases import snapshot,PROMPTS

HERE=Path(__file__).resolve().parent
BIN=HERE/"build"/"qwen"
BF=BIN.with_name("qwen-bf16")
path=snapshot("0.6")
tokenizer=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
extra=[" ","   ","🙂🚲","😍🇹🇼","He’s not he's, we'll I'M I'D O'Leary.\n",
       "Cafe\u0301 與 Café","第一行\r\n第二行\t尾端  ","中\n\n文",
       "땡큐 반갑습니다","東京駅まで何分？","👩🏽‍🔬 loves α-β","  x  \n  y  ","𠀋",
       "١٢٣٤ １２３", "你有 13,008,941 個字。","🫶🏼\u200d⚕️","\t","e\u0301"*513,"x"*1025]
d=hashlib.sha256()


def run(text,n=1,split=2,exe=BIN,root=path):
    return sp.run([exe,root,text,str(n),str(split),"0"],text=True,capture_output=True,timeout=45)


def rows(result):
    if result.returncode:
        raise RuntimeError(result.stderr)
    return {s.split()[0]:list(map(int,s.split()[1:])) for s in result.stdout.splitlines()}


for text in [*PROMPTS.values(),*extra]:
    ids=tokenizer.apply_chat_template([dict(role="user",content=text)],add_generation_prompt=True,
                                      enable_thinking=False)
    got=rows(run(text))["prompt"]
    if ids!=got:
        raise AssertionError((text[:36],ids[:18],got[:18]))
    d.update(json.dumps(got).encode())
print("BPE",len(extra)+len(PROMPTS),"PASS",d.hexdigest())
for n in (1,2,3,15,16,17,31,32,33,96):
    results=[rows(run(PROMPTS["sky"],n,0)),rows(run(PROMPTS["sky"],n,1)),
             rows(run(PROMPTS["sky"],n,1,BF))]
    assert results[0]["output"]==results[1]["output"]==results[2]["output"]
    assert len(results[0]["output"])==min(n,43)
print("PASS 30 pipeline boundaries and early EOS")
negatives=[("",1),("broken",0),("broken",4097),("<|im_end|>",1),("</think>",1),
           ("0"*4200,1),("x"*32769,1)]
for text,limit in negatives:
    r=run(text,limit)
    assert r.returncode>0,(text[:25],limit,r.stderr)
with tempfile.TemporaryDirectory() as folder:
    work=Path(folder)
    for key in ("config.json","merges.txt","model.safetensors"):
        (work/key).symlink_to(path/key)
    for key in ("config.json","merges.txt","model.safetensors"):
        # Never write through a symlink to a real weight or tokenizer file.
        fixture=work/key
        fixture.unlink()
        if key=="model.safetensors":
            fixture.write_bytes(b"\xff"*8)
        else:
            original=(path/key).read_bytes()
            fixture.write_bytes(b"?"+original[1:])
        for method in (BIN,BF):
            r=run("input",1,1,method,work)
            assert r.returncode>0 and ("digest" in r.stderr or "header" in r.stderr),r.stderr
        fixture.unlink()
        fixture.symlink_to(path/key)
print("PASS 7 rejected inputs and 6 rejected model fixtures")
