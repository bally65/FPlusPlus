"""Convert Instruments' ID/IDREF XML tables to application-only timestamps."""
import csv,sys,statistics,re
from pathlib import Path
from xml.etree import ElementTree as ET
prefix,out=sys.argv[1:]
def rows(key):
    root=ET.parse(prefix+'-'+key+'.xml')
    refs={e.get('id'):e for e in root.iter() if e.get('id')}
    def resolve(el):
        return refs[el.get('ref')] if el.get('ref') else el
    for row in root.iter('row'):
        a=[resolve(e) for e in row]
        yield int(a[0].text),a,[e.get('fmt','') for e in a],resolve
ane=[(s,s+int(a[1].text)) for s,a,f,_ in rows('ane-hw-intervals')
     if f[4]=='fxproj_main__Op0_AneInference Prediction' and f[5]=='Active']
gpu=[];proc=set()
for s,a,f,_ in rows('metal-gpu-intervals'):
    if f[2]=='Compute' and f[7]=='Active' and 'Compute Command' in f[6] and re.fullmatch(r'fxauto \(\d+\)',f[10]):
        proc.add(f[10])
        gpu.append((s,s+int(a[1].text)))
cpu=[s for s,a,f,resolve in rows('time-profile') if f[2] in proc and f[4]=='Running'
     and len(a[-1]) and resolve(a[-1][0]).get('name')=='fpp_part']
if not (ane and gpu and cpu and len(proc)==1):raise SystemExit('missing device data or ambiguous process')
if len(ane)!=len(gpu):raise SystemExit(f'unmatched prediction counts {len(ane)} vs {len(gpu)}')
# Each synchronous call has one dispatch and one prediction, with a barrier before the next.
overlap=[];triple=[]
for (s,t),(u,v) in zip(sorted(ane),sorted(gpu)):
    start=max(s,u);end=min(t,v)
    overlap.append(max(0,end-start))
    triple.extend(z for z in cpu if start<=z<end)
with open(out,'w',newline='') as fh:
    writer=csv.writer(fh,lineterminator="\n")
    writer.writerow(['event','start_ns','end_ns'])
    for label,seq in [('ane',ane),('gpu',gpu)]:
        writer.writerows((label,s,t) for s,t in seq)
    writer.writerows(('cpu_sample',s,'') for s in cpu)
print('predictions',len(ane),'gpu',len(gpu),'overlapping_pairs',sum(t>0 for t in overlap))
print('ANE_ms',sum(t-s for s,t in ane)/1e6,'GPU_ms',sum(t-s for s,t in gpu)/1e6,'overlap_ms',sum(overlap)/1e6)
print('fpp_part_running_samples',len(cpu),'inside_both',len(triple))
print('simultaneous_sample_ns',*triple[:20])
if not triple:raise SystemExit('no CPU sample during both device intervals')
