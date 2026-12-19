"""Reduce Instruments tables to relative intervals for this model and PID."""
from pathlib import Path
import collections
import csv
import hashlib
import json
import statistics
import sys
import xml.etree.ElementTree as ET


def load(prefix, table):
    tree=ET.parse(f"{prefix}-{table}.xml")
    refs={el.get("id"):el for el in tree.iter() if "id" in el.attrib}
    for row in tree.iter("row"):
        cells=[refs[x.get("ref")] if x.get("ref") else x for x in row]
        start=int(cells[0].text)
        yield start,start+int(cells[1].text),[el.get("fmt","") for el in cells]


def merged(spans):
    values=[]
    for start,end in sorted(spans):
        if end<=start:
            continue
        if values and start<=values[-1][1]:
            values[-1]=(values[-1][0],max(end,values[-1][1]))
        else:
            values.append((start,end))
    return values


def size(spans):
    return sum(b-a for a,b in merged(spans))


def intersect(one,two):
    return [(max(a,c),min(b,d)) for a,b in one for c,d in two if max(a,c)<min(b,d)]


def reduce(prefix):
    prefix=str(prefix)
    pid=int(Path(prefix+".pid").read_text())
    lines=Path(prefix+".out").read_text().splitlines()
    params=next(list(map(int,s.split()[1:]))for s in lines if s.startswith("measured "))
    h,g,a,n,elapsed,energy,heat0,heat1=params
    frames=[list(map(int,s.split()[1:]))for s in lines if s.startswith("frame ")]
    labels=next(s.split()[1] for s in lines if s.startswith("classes "))
    assert 0<g and 0<a and g+a<10000 and len(labels)==10000
    assert len(frames)==n and all(f[0]==i+1 and len(f)==11 for i,f in enumerate(frames))
    ane=merged([(s,e) for s,e,v in load(prefix,"ane-hw-intervals") if v[2]=="Apple Neural Engine"
                and v[4]=="vision_main__Op0_AneInference Prediction" and v[5]=="Active"])
    commands=collections.defaultdict(list)
    for s,e,v in load(prefix,"metal-gpu-intervals"):
        if v[2]=="Compute" and v[7]=="Active" and v[10]==f"classify ({pid})" and "Compute Command" in v[6]:
            commands[v[15]].append((s,e))
    groups=sorted([merged(events) for events in commands.values()])
    # One custom convolution probe and five warmups precede the measured series.
    if len(groups)!=n+6 or not ane:
        raise ValueError(("incomplete hardware trace",len(groups),len(ane),n))
    groups=groups[-n:]
    offsets=[t-u for f,spans in zip(frames,groups)
             for t,u in ((f[3],spans[0][0]),(f[4],spans[-1][1]))]
    offset=round(statistics.median(offsets))
    skew=[max(abs(f[3]-offset-group[0][0]),abs(f[4]-offset-group[-1][1]))
          for f,group in zip(frames,groups)]
    if statistics.median(skew)>2000:
        raise ValueError("CPU and Metal clocks are not aligned")
    zero=min(frames[0][1],frames[0][5])-offset
    selected=[]
    details=[]
    for f,gpu,error in zip(frames,groups,skew):
        c0,c1=f[7]-offset,f[8]-offset
        a0,a1=f[5]-offset,f[6]-offset
        # Require both the model-specific hardware event and its containment
        # in this worker's time interval. No benefit inferred from a missing row.
        active=[(s,e) for s,e in ane if s>=a0 and e<=a1]
        selected.extend(active)
        both=intersect(active,gpu)
        concurrent=intersect(both,[(c0,c1)])
        # The process does not have a CPU cycle-by-cycle trace. Subtract
        # estimated non-running time and an allowance for clock granularity.
        active_cpu=f[10]-f[9]
        allowance=max(0,c1-c0-active_cpu)+2*(error+100)
        bound=max(0,size(concurrent)-allowance) if error<=2000 else 0
        details.append(dict(frame=f[0],cpu_start=c0-zero,cpu_end=c1-zero,thread_cpu_ns=active_cpu,
            core_start=a0-zero,core_end=a1-zero,ane_events=len(active),ane_ns=size(active),
            gpu_ns=size(gpu),gpu_ane_ns=size(both),three_window_ns=size(concurrent),
            adjusted_window_ns=bound,clock_difference_ns=error,
            gpu_intervals="|".join(f"{x-zero}-{y-zero}"for x,y in gpu),
            ane_intervals="|".join(f"{x-zero}-{y-zero}"for x,y in active)))
    assert len(merged(selected))==len(selected)
    with Path(prefix+".csv").open("w",newline="") as out:
        w=csv.DictWriter(out,fieldnames=details[0],lineterminator="\n")
        w.writeheader()
        w.writerows(details)
    info=dict(batch_rows=h,metal_rows=g,core_rows=a,cpu_rows=10000-g-a,frames=n,
        elapsed_ns=elapsed,process_cpu_nj=energy,thermal_start=heat0,thermal_end=heat1,
        labels_sha256=hashlib.sha256(labels.encode()).hexdigest(),gpu_commands=len(groups),
        clock_delta_max_ns=max(skew),clock_delta_median_ns=statistics.median(skew),
        recorded_predictions=len(ane),matched_predictions=len(selected),
        frames_without_ane=sum(d["ane_events"]==0 for d in details))
    for attr in ("ane_ns","gpu_ns","gpu_ane_ns","three_window_ns","adjusted_window_ns"):
        info[attr]=sum(d[attr] for d in details)
        info[attr[:-3]+"_frames"]=sum(d[attr]>0 for d in details)
    Path(prefix+".json").write_text(json.dumps(info,indent=2)+"\n")
    print(json.dumps(info))


if __name__=="__main__":
    reduce(sys.argv[1])
