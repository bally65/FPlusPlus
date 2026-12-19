"""Read a pinned Libxc release as data and index generated formula helpers."""
from pathlib import Path
from dataclasses import dataclass
import hashlib
import re
import tarfile
import urllib.request

VERSION="7.2.1"
URL=f"https://gitlab.com/libxc/libxc/-/archive/{VERSION}/libxc-{VERSION}.tar.bz2"
EXPECTED="fc85672f1bc617152075732e64590fc5120526d726a4aa9b6b8489a341783455"
PROCEDURE=re.compile(r"^GPU_DEVICE_FUNCTION static inline void XC_CAT\((\w+), _KMAX\)\((.+?)\) \{\n(.*?)^\}",re.M|re.S)
DEPENDENCY=re.compile(r"XC_CAT\((\w+), _KMAX\)")
LHS=re.compile(r"const double (\w+) = (.*);")
OUTPUT=re.compile(r"out\[(\d+)\] = (.*);")
TEMP=re.compile(r"double (_hc\d+)\[.*\];")
CAPTURE=re.compile(r"(?:params|p)->[A-Za-z_]\w*(?:\[\d+\])*")
INVOKE=re.compile(r"(?:if\((.+)\) )?XC_CAT\((\w+), _KMAX\)\(p, (.*), (_hc\d+)\);")
APPLY=re.compile(r"\b([a-zA-Z_]\w*)\s*\(")
BUILTINS={"my_piecewise3","my_piecewise5","xc_powinv","xc_powr","xc_powi",
          "pow","exp","xc_expm1","xc_log1p","log","atan","tanh","asinh","xc_asinh",
          "erfc","atan2","sin","cos","acos","log1p","xc_product_difference","XC_CAT","for","if"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def extract(archive,target,download=False):
    if not archive.exists() and download:
        with urllib.request.urlopen(URL,timeout=120) as f:
            data=f.read(128*1024**2)
        if sha(data)!=EXPECTED:
            raise ValueError("invalid download digest")
        with archive.open("xb")as f:
            f.write(data)
    if sha(archive.read_bytes())!=EXPECTED:
        raise ValueError("unexpected Libxc archive")
    target.mkdir(parents=True,exist_ok=False)
    with tarfile.open(archive,"r|bz2")as src:
        for item in src:
            if not item.isfile():
                continue
            name=item.name.removeprefix(f"libxc-{VERSION}/")
            if name not in ("COPYING","CITATION.cff","AUTHORS","src/util.h") and not re.fullmatch(
                r"src/maple2c/[a-z0-9_]+/[a-zA-Z0-9_]+\.c",name):
                continue
            path=target/name
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb")as stream:
                stream.write(src.extractfile(item).read())


@dataclass
class Function:
    index:int
    fingerprint:str
    src:str
    line:int
    name:str
    args:list
    text:str
    children:dict
    params:list
    outputs:int
    count:int
    depth:int
    reason:str=""
    unit:int=-1

    @property
    def symbol(self):
        return f"xc_{self.index:04}"


def collect(root):
    canon={}
    refs=[]
    accepted=[]
    for file in sorted((root/"src/maple2c").glob("*/*.c")):
        text=file.read_text()
        relative=file.relative_to(root).as_posix()
        local={}
        for m in PROCEDURE.finditer(text):
            name,header,body=m.groups()
            if name in local:
                raise ValueError(("duplicate function name",relative,name))
            if not re.fullmatch(r"const xc_func_type \*p, (?:double \w+, )+double \*out",header):
                raise ValueError(header)
            args=re.findall(r"double (\w+),",header)
            calls=DEPENDENCY.findall(body)
            children={k:local[k] for k in calls if k in local}
            reason=""
            if len(children)<len(set(calls)):
                reason="missing dependency"
            if any(f.reason for f in children.values()):
                reason="unavailable dependency"
            key=sha((header+"\n"+body+"\n"+"\n".join(k+":"+c.fingerprint for k,c in children.items())).encode())
            line=text.count("\n",0,m.start())+1
            if key not in canon:
                lines=[s.strip() for s in body.splitlines()]
                unknown=set(APPLY.findall(body))-BUILTINS
                if unknown:
                    reason="unsupported operator "+",".join(sorted(unknown))
                indices=[]
                params=set()
                count=0
                for statement in lines:
                    if not statement or statement=="#endif" or re.fullmatch(r"#if _KMAX >= [1-4]",statement):
                        continue
                    if statement.startswith("const ") and "*params =" in statement:
                        continue
                    if statement.startswith("for(int _i__hc") and statement.endswith(" = 1.0;"):
                        continue
                    if TEMP.fullmatch(statement):
                        continue
                    params.update(CAPTURE.findall(statement))
                    if LHS.fullmatch(statement):
                        count+=1
                    elif (output:=OUTPUT.fullmatch(statement)):
                        indices.append(int(output[1]))
                    elif not INVOKE.fullmatch(statement):
                        reason="other statement"
                n=max(indices,default=-1)+1
                if not n or set(indices)!=set(range(n)):
                    reason="non-contiguous results"
                depth=max([child.depth+1 for child in children.values()]+[0])
                index=len(accepted)if not reason else -1
                fun=Function(index,key,relative,line,name,args,body,children,sorted(params),n,count,depth,reason)
                canon[key]=fun
                if not reason:
                    accepted.append(fun)
            current=canon[key]
            local[name]=current
            refs.append((relative,line,name,key,current.index,current.reason))
    return accepted,refs,list(canon.values())
