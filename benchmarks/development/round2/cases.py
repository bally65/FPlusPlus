"""Independent validation data for the follow-up development tasks."""
import bisect
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random

HERE=Path(__file__).resolve().parent
TASKS=json.loads((HERE/"tasks.json").read_text())
INT_TASKS={"loglines","words","catalog","fields","islands","increasing","coins","slice"}


def csv(rows):
    return "".join(",".join(map(str,row))+"\n"for row in rows)


def samples(name,phase,i):
    r=random.Random("fpp-compare-2.%s.%s.%02d"%(name,phase,i))
    n=i+(2 if phase=="development" else 4)
    if name=="loglines":
        lines=[r.choice(["INFO ","ERROR ","ERROR","error "," ERROR ",""]) +
               r.choice(["錶 🕓","cold","δ","23","10.25",""]) for _ in range(4*n)]
        if phase=="development"and i==0:lines=["ERROR","error","  ERROR 404",""]
        if i==1:lines[0]="ERROR 🍇"
        text="".join(t+r.choice(["\r\n","\n"]) for t in lines)
        if i%2 and lines[-1]:text=text.rstrip("\r\n")
        found=[(j,len(s))for j,s in enumerate(lines)if s[:6]=="ERROR "]
        return text,[len(found),max((width for j,width in found),default=0),found[0][0]if found else -1]
    if name=="words":
        if phase=="development"and i==0:return "",[0,0,0,0]
        vocab=["Open","open","一","二","三","🌏","R&D","`","a-b","é","e\u0301","長江","a","B"]
        words=r.choices(vocab[:min(14,n+4)],k=r.randint(n,n*8))
        if phase=="held"and i==0:words=[]
        freq=Counter(words)
        txt=r.choice(["\t"," ","\n"])+"".join(word+r.choice(["\u3000","\n\n","\u202f","\t "," ","\u00A0"])for word in words)
        return txt,[len(words),len(freq),list(freq.values()).count(1),max(freq.values(),default=0)]
    if name=="catalog":
        products=[];missing=0;value=0
        for k in range(0 if phase=="development" and i==0 else n*2):
            price=r.randint(-12,529)
            quantity=1 if r.random()<.5 else r.randint(0,7)
            row={"price":price,"description":r.choice(["f++","單價🌏","qty","/"])}
            if quantity!=1 or r.random()<.2:row["quantity"]=quantity
            else:missing+=1
            products.append(row)
            value+=price*quantity
        return json.dumps(dict(products=products),ensure_ascii=bool(i%2),indent=i%3),[len(products),missing,value]
    if name=="fields":
        rows=[]
        for j in range(1+n*2):
            toks=r.choices(["","a"," ","空白","ab","5","🍎"],k=r.randint(2,10))
            rows.append(toks)
        return "".join("::".join(row)+"\n"for row in rows),[
            sum(map(len,rows)),sum(row.count("")for row in rows),max(map(len,rows))]
    if name=="angles":
        data=[(r.randint(-100,100)/4,r.randint(-500,500)/16)for _ in range(n*3)]
        x,y=zip(*data)
        assert any(x)and any(y)
        normx=math.hypot(*x);normy=math.hypot(*y);gap=math.dist(x,y)**2
        dot=math.fsum(a*b for a,b in data)
        return csv(data),[dot,dot/normx/normy,gap]
    if name=="roughness":
        seq=[r.randint(-900,900)/8 for _ in range(n*4-5)]
        delta=[b-a for a,b in zip(seq,seq[1:])]
        mag=[abs(b-a)for a,b in zip(delta,delta[1:])]
        return csv(zip(seq)),[math.fsum(mag),math.fsum(k*k for k in mag),max(mag)]
    if name=="area":
        ts=sorted(r.sample(range(-200,201),n+1))
        pairs=[(t/4,r.randint(-200,200)/16)for t in ts]
        pieces=[(s-t)*(p+q)/2 for (t,p),(s,q)in zip(pairs,pairs[1:])]
        total=math.fsum(pieces)
        return csv(pairs),[total,4*total/(ts[-1]-ts[0]),math.fsum(map(abs,pieces))]
    if name=="columns":
        data=[[r.randint(-501,501)/4 for _ in range(2+i%4)]for j in range(n*2)]
        errors=[x-math.fsum(col)/len(col)for col in zip(*data)for x in col]
        return csv(data),[math.fsum(d*d for d in errors),max(map(abs,errors))]
    if name=="islands":
        size=2*i+(2 if phase=="development"else 3)
        graph=[[0]*size for _ in range(size)]
        groups=[{v}for v in range(size)]
        for v in range(size):
            for w in range(v):
                if r.random()<(i%4)/12:
                    graph[v][w]=graph[w][v]=1
                    hits=[g for g in groups if (v in g or w in g)]
                    if len(hits)==2:
                        hits[0].update(hits[1])
                        groups.remove(hits[1])
        return csv(graph),[len(groups),max(map(len,groups))]
    if name=="increasing":
        seq=[r.randint(-12,12)for _ in range(1+i*8+(3 if phase=="held"else 0))]
        tails=[]
        for x in seq:
            j=bisect.bisect_left(tails,x)
            if j==len(tails):tails.append(x)
            else:tails[j]=x
        return csv(zip(seq)),[len(tails)]
    if name=="coins":
        seq=r.choices(range(1,81),k=n)
        if i==0:seq=[61,77] if phase=="development" else [11,22]
        if i==1:seq.extend([7,15,7])
        reachable={0}
        for count in range(1,61):
            reachable={q+k for q in reachable for k in seq if q+k<=60}
            if 60 in reachable:return csv(zip(seq)),[count]
        return csv(zip(seq)),[-1]
    if name=="slice":
        seq=[r.randint(-100,-2 if i<=1 else 100) for _ in range(1+5*i+(3 if phase=="held"else 0))]
        return csv(zip(seq)),[max(sum(seq[a:b])for a in range(len(seq))for b in range(a+1,len(seq)+1))]
    raise ValueError(name)


def examples(root):
    records=[]
    for task in TASKS:
        name=task["id"]
        for phase in ("development","held"):
            for index in range(10):
                raw,values=samples(name,phase,index)
                path=root/name/phase/f"{index}.txt"
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(raw.encode())
                records.append(dict(task=name,phase=phase,case=index,sha256=hashlib.sha256(raw.encode()).hexdigest(),expected=values))
    return records
