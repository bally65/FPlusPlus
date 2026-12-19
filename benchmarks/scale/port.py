"""Port Libxc scalar derivative functions into typed F++ and a C++ reference.

Source release 7.2.1, MPL-2.0. Only its pinned numerical subset is accepted.
The generated directories retain the upstream license, authors and citation.
"""
from pathlib import Path
import argparse
import csv
import json
import re
import sys
from collections import Counter
from read_xc import collect,extract,VERSION,URL,EXPECTED,sha,INVOKE,CAPTURE,OUTPUT,LHS,TEMP,DEPENDENCY

THIS=Path(__file__).resolve().parent
ALIASES={"xc_powi":"integer_power","xc_powr":"fractional_power","xc_powinv":"reciprocal_power",
         "xc_asinh":"inverse_sinh","asinh":"inverse_sinh","xc_log1p":"log_plus1","log1p":"log_plus1",
         "xc_expm1":"exp_m1","erfc":"complement","pow":"real_power","xc_product_difference":"product_difference",
         "my_piecewise3":"branch","my_piecewise5":"choose_three"}
SCALAR={"log","exp","sin","cos","acos","atan","atan2","tanh"}
CONST={"M_PI":3.141592653589793,"M_PI_2":1.5707963267948966,"M_2_PI":0.6366197723675814,
       "M_LN2":0.6931471805599453,"M_CBRT3":1.4422495703074083,"M_CBRTPI":1.4645918875615233,
       "M_CBRT2":1.2599210498948732,"XC_MIN":sys.float_info.min,"XC_EPSILON":sys.float_info.epsilon}
NUMBER=re.compile(r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
TOKEN=re.compile(CAPTURE.pattern+r"|\b_hc\d+\[\d+\]|"+NUMBER.pattern+
                 r"|[A-Za-z_]\w*|!=|==|<=|>=|&&|\|\||[-+/*<>()!,]|\s+")
NOTE="Libxc 7.2.1 generated expressions, with adapted interfaces. MPL-2.0. See COPYING and provenance.tsv."

def expression(source,f,slots):
    result=[]
    at=0
    for match in TOKEN.finditer(source):
        if match.start()!=at:raise ValueError((f.name,source[max(0,at-20):at+44]))
        at=match.end()
        s=match[0]
        if CAPTURE.fullmatch(s):
            result.append(f"cfg[{slots[s]}]")
        elif s.startswith("_hc") and s.endswith("]"):
            result.append("v"+s)
        elif NUMBER.fullmatch(s):
            result.append("f64("+s+")")
        elif s in CONST:
            result.append("f64("+repr(CONST[s])+")")
        elif s in ALIASES:
            result.append("op."+ALIASES[s])
        elif s in SCALAR:
            result.append(s)
        elif s in ("&&","||","!"):
            result.append({"&&":" and ","||":" or ","!":" not "}[s])
        elif s[0].isalpha() or s[0]=="_":
            result.append("v"+s)
        else:
            result.append(s)
    if at!=len(source):raise ValueError((source[at:],f.name))
    return "".join(result).strip()


def fplus(f,slots):
    args="".join(", v"+x+": f64"for x in f.args)
    lines=[f"# {f.src} L{f.line}  {f.name}",f"def {f.symbol}(cfg: tensor[f64,1]{args}) -> tensor[f64,1]:",
           f"    answer=dynamic(f64(zeros({f.outputs})))"]
    assignments=0
    widths={}
    for raw in f.text.splitlines():
        s=raw.strip()
        if (not s or s.startswith("#") or s.startswith("const ")and "*params =" in s
                or s.startswith("for(int _i__hc")):
            continue
        if (decl:=TEMP.fullmatch(s)):
            widths[decl[1]]=True
            continue
        if (item:=INVOKE.fullmatch(s)):
            cond,called,args,out=item.groups()
            dep=f.children[called]
            prefix="" if dep.unit==f.unit else f"unit{dep.unit:03}."
            rhs=f"{prefix}{dep.symbol}(cfg,{expression(args,f,slots)})"
            if out not in widths:raise ValueError((f.name,out))
            if cond:
                lines.extend(["    if "+expression(cond,f,slots)+":",f"        v{out}={rhs}","    else:",
                              f"        v{out}=dynamic(f64(ones({dep.outputs})))"])
            else:
                lines.append(f"    v{out}={rhs}")
            continue
        if (item:=OUTPUT.fullmatch(s)):
            lines.append(f"    answer[{item[1]}]="+expression(item[2],f,slots))
            continue
        if (item:=LHS.fullmatch(s)):
            lines.append("    v"+item[1]+"="+expression(item[2],f,slots))
            assignments+=1
            continue
        raise ValueError(("unknown source",f.name,s[:50]))
    assert assignments==f.count
    lines.append("    return answer")
    return "\n".join(lines)+"\n"


def cpp_header(root):
    src=(root/"src/util.h").read_text()
    parts=["// "+NOTE,"#pragma once","#include <cmath>","#include <cfloat>","#include <cstdio>",
           "#include <cstdlib>","#include <vector>","#define _KMAX 4","#define CBRT(x) cbrt(x)",
           "#define GPU_FUNCTION", "#define xc_asinh(x) asinh(double(x))",
           "#define xc_log1p(x) log1p(double(x))","#define xc_expm1(x) expm1(double(x))",
           "#define FP_FAST_FMA 1"]
    for key,value in CONST.items():
        parts.extend([f"#ifndef {key}",f"#define {key} {value!r}","#endif"])
    for name in ("xc_powi","xc_powinv","xc_powr","xc_product_difference"):
        match=re.search(r"^GPU_FUNCTION static inline double\s+"+name+r"\(.*?^\}",src,re.M|re.S)
        if not match:raise ValueError(name)
        parts.append(match[0])
    parts.extend(re.findall(r"^#define my_piecewise[35].*$",src,re.M))
    return "\n".join(parts)+"\n"


def signature(f):
    return f"void {f.symbol}(const double *p,"+"".join("double "+n+","for n in f.args)+"double *out)"


def reference(f,slots):
    body="\n".join(s for s in f.text.splitlines() if not ("const "in s and "*params =" in s))
    body=CAPTURE.sub(lambda m:f"p[{slots[m[0]]}]",body)
    body=DEPENDENCY.sub(lambda m:f.children[m[1]].symbol,body)
    return "// "+f.src+" L"+str(f.line)+"\n"+signature(f)+" {\n"+body+"\n}\n"


def write_units(accepted,aliases,slots,out,root):
    froot=out/"fpp"
    croot=out/"cpp"
    froot.mkdir();croot.mkdir()
    for name in ["COPYING","AUTHORS","CITATION.cff"]:
        (out/name).write_bytes((root/name).read_bytes())
    (out/"NOTICE").write_text(NOTE+"\n"+URL+"\nRaw expressions appear with changed function names, "
                              "types, parameter storage, control flow and output storage.\n")
    (froot/"primitives.fplus").write_bytes((THIS/"primitives.fplus").read_bytes())
    (croot/"primitive.hpp").write_text(cpp_header(root))
    groups={}
    for f in accepted:groups.setdefault(f.unit,[]).append(f)
    fmain=["# "+NOTE]
    cmain=['// '+NOTE,'#include "primitive.hpp"']
    for unit,functions in groups.items():
        deps=sorted({c.unit for f in functions for c in f.children.values() if c.unit!=unit})
        tag=f"unit{unit:03}"
        front=["# "+NOTE,"import primitives as op"]+[f"import unit{d:03}" for d in deps]
        cpp=['// '+NOTE,'#include "primitive.hpp"',f'#include "{tag}.hpp"']+[f'#include "unit{d:03}.hpp"'for d in deps]
        heads=["// "+NOTE,"#pragma once"]+[signature(f)+";"for f in functions]
        fmain.append("import "+tag)
        cmain.append(f'#include "{tag}.hpp"')
        fw=[f"def verify_{unit}(table: tensor[f64,2]) -> i32:"]
        cw=[f"void verify_{unit}(const double *table){{"]
        heads.append(f"void verify_{unit}(const double *table);")
        for f in functions:
            front.append(fplus(f,slots))
            cpp.append(reference(f,slots))
            row=aliases[f.index]
            n=len(f.args)
            args=",".join(f"line[{idx}]" for idx in range(n))
            fw.extend([f"    line=table[{row},:]",f"    values={f.symbol}(line,{args})",
                       f'    print("k{f.index}",values)'])
            cargs=",".join(f"line[{idx}]"for idx in range(n))
            cw.extend([f"  {{ const double *line=table+{row}*{len(slots)+16}; double out[{f.outputs}];",
                       f"    {f.symbol}(line,{cargs},out);",
                       f'    printf("k{f.index}"); for (double x:out) printf(" %.17g",x); puts(""); }}'])
        fw.append("    return 1")
        cw.append("}")
        front.extend(fw);cpp.extend(cw)
        (froot/f"{tag}.fplus").write_text("\n".join(front)+"\n")
        (croot/f"{tag}.cpp").write_text("\n".join(cpp)+"\n")
        (croot/f"{tag}.hpp").write_text("\n".join(heads)+"\n")
    fmain.append("values=csv64(text_arg(1))")
    fmain.append(f"assert len(values)=={len(accepted)} and dim(values,1)=={16+len(slots)}")
    cmain+=["int main(int argc, char **argv){",
            "  if(argc!=2)return 2;",
            '  FILE *in=fopen(argv[1],"r"); if(!in)return 3;',
            f"  std::vector<double> table({len(accepted)}*{16+len(slots)});",
            '  for (double& x:table){if(fscanf(in,"%lf",&x)!=1)return 4; int c=fgetc(in);',
            r"    if(c!=',' && c!='\n')return 5;}",
            "  fclose(in);"]
    for unit in groups:
        fmain.append(f"assert unit{unit:03}.verify_{unit}(values)==1")
        cmain.append(f"  verify_{unit}(table.data());")
    cmain+=["  return 0;","}"]
    (froot/"main.fplus").write_text("\n".join(fmain)+"\n")
    (croot/"main.cpp").write_text("\n".join(cmain)+"\n")


def write_table(path,title,rows):
    with path.open("w",newline="")as file:
        writer=csv.writer(file,delimiter="\t",lineterminator="\n")
        writer.writerow(title.split())
        writer.writerows(rows)


def generate(root,dest,unit_size=1850,max_length=10000,first=None):
    accepted,refs,all_functions=collect(root)
    chosen=[]
    selected={}
    reasons=Counter(f.reason for f in all_functions if f.reason)
    for f in accepted:
        if f.count>max_length:
            reasons["over unit budget"]+=1
            continue
        if any(c.index not in selected for c in f.children.values()):
            reasons["unselected dependency"]+=1
            continue
        if first is not None and len(chosen)==first:break
        selected[f.index]=len(chosen)
        chosen.append(f)
    if not chosen:raise ValueError("empty project")
    slots={name:i+16 for i,name in enumerate(sorted({x for f in chosen for x in f.params}))}
    dest.mkdir(parents=True,exist_ok=False)
    unit=0;count=0
    for f in chosen:
        if count and count+f.count+f.outputs>unit_size:
            count=0;unit+=1
        f.unit=unit
        count+=f.count+f.outputs
    write_units(chosen,selected,slots,dest,root)
    write_table(dest/"provenance.tsv","file line helper sha256 user_id reason",
                [(src,ln,name,key,idx if idx in selected else "-",reason if idx in selected or reason else "not selected")
                 for src,ln,name,key,idx,reason in refs])
    write_table(dest/"functions.tsv","row id unit symbol output_count formula_lines arguments children",
                [(row,f.index,f.unit,f.name,f.outputs,f.count,",".join(f.args),
                  ",".join(str(c.index)for c in f.children.values())) for row,f in enumerate(chosen)])
    (dest/"fields.json").write_text(json.dumps(slots,indent=2,sort_keys=True)+"\n")
    files=sorted([q for subdir in ("fpp","cpp")for q in (dest/subdir).glob("*")if q.is_file()])
    def code_count(s):
        return sum(bool(line.strip()) and not line.lstrip().startswith(("#","//","/*","*","}","{")) for line in s.splitlines())
    counts={sub:sum(code_count(p.read_text()) for p in files if p.parent.name==sub)for sub in ("fpp","cpp")}
    (dest/"source.sha256").write_text("".join(f"{sha(p.read_bytes())}  {p.relative_to(dest)}\n"for p in files))
    report=dict(upstream=URL,sha256=EXPECTED,occurrences=len(refs),unique=len(all_functions),
                accepted=len(chosen),modules=unit+1,fields=len(slots),
                formulas=sum(f.count for f in chosen),outputs=sum(f.outputs for f in chosen),
                executable_source_lines=counts,other=dict(reasons),
                unit_size=unit_size,max_function=max_length,first=first)
    (dest/"project.json").write_text(json.dumps(report,indent=2)+"\n")
    print({key:v for key,v in report.items()if key not in {"other","upstream","sha256"}})


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("target",type=Path)
    ap.add_argument("--archive",type=Path,default=Path(f"libxc-{VERSION}.tar.bz2"))
    ap.add_argument("--source",type=Path,help="trusted local source tree instead of the pinned archive")
    ap.add_argument("--download",action="store_true")
    ap.add_argument("--unit-size",type=int,default=1850)
    ap.add_argument("--max-length",type=int,default=10000)
    ap.add_argument("--first",type=int)
    args=ap.parse_args()
    root=args.source
    if root is None:
        root=args.target.with_name(args.target.name+"-upstream")
        extract(args.archive,root,args.download)
    generate(root,args.target,args.unit_size,args.max_length,args.first)
