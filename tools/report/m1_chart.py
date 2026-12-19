"""Generate the M1 matrix figure solely from validated, paired observations."""
import csv
import html
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
RESULTS=ROOT/"benchmarks/results/m1"
DEST=ROOT/"assets/m1-matrix.svg"


def host(folder):
    setup=json.loads((folder/"setup.json").read_bytes())
    with (folder/"summary.csv").open()as f:
        data={(r["n"],r["variant"]):r for r in csv.DictReader(f)
              if r["language"]=="fpp" and r["variant"]!="packed"}
    if len(data)!=8 or any(r["threshold"]!="strong" for r in data.values()):
        raise ValueError("review the evidence before redrawing")
    return setup["machine"]["cpu"].split()[2],data


def chart():
    results=[host(RESULTS/("round"+str(i))) for i in (1,2,3)]
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 690" width="1280" height="690" role="img" aria-labelledby="title desc">',
         '<title id="title">F++ and proof-enabled Rattle on checked i32 matrix loops</title>',
         '<desc id="desc">Three CPU hosts each ran ten paired trials per configuration. F++ kernels were faster on every row. End-to-end differences were smaller. F++ used more peak memory.</desc>',
         '<rect width="1280" height="690" rx="20" fill="#091626"/>']
    colors=("#57e3bf","#74baff","#ffbd70")
    white,dim,grid="#f5faff","#adbed4","#2a3b53"

    def label(x,y,content,size=17,color=white,weight=400,anchor="start",mono=False):
        font="ui-monospace,Menlo,Consolas,monospace" if mono else "system-ui,Arial,sans-serif"
        out.append(f'<text x="{x}" y="{y}" font-family="{font}" text-anchor="{anchor}" font-weight="{weight}" font-size="{size}" fill="{color}">{html.escape(content)}</text>')

    def rule(x,y,end,bottom,color=grid,width=1):
        out.append(f'<path d="M{x:.2f} {y:.1f}L{end:.2f} {bottom:.1f}" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>')

    def dot(x,y,i):
        out.append(f'<circle cx="{x:.2f}" cy="{y}" r="4.1" fill="{colors[i]}"/>')

    def pos(v):
        if not 0<=v<=13:
            raise ValueError("revise chart axis")
        return 212+v*33

    label(40,49,"F++    /    M1     ·     EXPERIMENTAL",17,colors[0],650)
    label(40,95,"Checked i32 matrix multiplication",37,white,680)
    label(40,129,"Each host ran both compilers on one logical CPU. Each dot is the median of 10 paired kernel speed ratios.",19,dim)
    for i,(name,_) in enumerate(results):
        x=45+205*i
        dot(x,165,i)
        label(x+15,171,"EPYC "+name,17,colors[i],600)
    label(1238,171,"600 processes   /   0 failed",17,dim,550,"end")
    rule(40,191,1238,191)
    for x,text in [(40,"N"),(124,"Order"),(228,"Kernel speed"),(750,"Kernel"),(931,"Process"),(1135,"Peak RSS")]:
        label(x,218,text,17,white,650,"start" if x<650 else "middle")
    label(40,242,"Square",14,dim)
    for tick in (1,3,5,7,9,11,13):
        x=pos(tick)
        label(x,242,f"{tick}×",14,dim,400,"middle")
        rule(x,253,x,599,"#647692" if tick==1 else grid,1.5 if tick==1 else 1)
    for x,title in ((750,"Rattle / F++"),(931,"Rattle / F++"),(1135,"F++ / Rattle")):
        label(x,242,title,15,dim,400,"middle")
    for idx,n in enumerate(("128","256","512","1024")):
        y0=275+idx*86
        label(40,y0+24,n,21,white,650)
        for row,order in enumerate(("naive","reordered")):
            y=y0+row*40
            label(124,y+5,("i-j-k","i-k-j")[row],17,dim,550,"start",True)
            values=[dataset[(n,order)] for _,dataset in results]
            for i,data in enumerate(values):
                y1=y+10*(i-1)
                rule(pos(float(data["lower"])),y1,pos(float(data["upper"])),y1,colors[i],2.6)
                dot(pos(float(data["paired_speedup"])),y1,i)
            for x,k,color,digits in [(750,"paired_speedup",colors[0],2),(931,"wall_speedup",white,3),(1135,"rss_cost",colors[2],2)]:
                a=[float(r[k]) for r in values]
                label(x,y+6,f"{min(a):.{digits}f}–{max(a):.{digits}f}×",17,color,550,"middle",True)
        rule(40,y0+63,1238,y0+63)
    label(40,629,"Columns span the three host medians. Whiskers mark the second and ninth ordered ratios. Process time includes warm-up.",16,dim)
    label(40,658,"Above 1× means faster F++ in the time columns and higher F++ memory use in the RSS column. FP64 packing is excluded.",16,dim)
    out.append('</svg>')
    return "\n".join(out)+"\n"


if __name__=="__main__":
    rendered=chart()
    if sys.argv[1:]==["--write"]:
        DEST.write_text(rendered)
    elif sys.argv[1:] or DEST.read_text()!=rendered:
        raise SystemExit("expected a matching chart or --write")
    print("PASS three-host chart recovered from 24 matched configurations")
