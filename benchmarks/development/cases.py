"""Deterministic, language-independent fixtures and expected numeric fields."""
from pathlib import Path
from collections import Counter
from itertools import groupby,accumulate
from functools import lru_cache
from fractions import Fraction
import hashlib
import json
import math
import random
import re

HERE=Path(__file__).resolve().parent
TASKS=json.loads((HERE/"tasks.json").read_text())
SETS=("development","held")
INT_TASKS={"runs","labels","items","brackets","gradient","gram","routes","distance","spans","packing"}


def csv(rows):
    return "".join(",".join(map(str,row))+"\n"for row in rows)


def distance(x,y):
    @lru_cache(maxsize=None)
    def best(i,j):
        if i*j==0:return i+j
        if x[i-1]==y[j-1]:return best(i-1,j-1)
        return 1+min(best(i-1,j),best(i,j-1),best(i-1,j-1))
    return best(len(x),len(y))


def make(name,phase,num):
    r=random.Random("fpp-dev-2026.1-%s-%s-%d"%(name,phase,num))
    if phase=="held" and num<5:
        # Preserve boundary cases in the first set and make each held input new.
        num=5+num
    if name=="runs":
        seq={0:[10],1:[13]*7,2:[10,11,12,10,15,16,0],3:[-7,1,11,26]}
        data=seq.get(num,[r.randint(-7,31)for _ in range(110+num*23)])
        ranges=[]
        index=0
        for active,block in groupby(data,lambda t:t>10):
            n=len(list(block))
            if active:ranges.append((n,-index))
            index+=n
        high,negative=max(ranges,default=(0,1))
        return csv([[i]for i in data]),[len(ranges),high,-negative]
    if name=="labels":
        labels=["正","循環 資料","葡萄🍇","F++","🌏","air","é","e\u0301","🚲輪","05","line two"]
        data={0:["line two"],1:["é","e\u0301","é","e\u0301"],2:["🚲輪","a","a","🚲輪"],3:["aa bb","🌏","🌏"]}
        seq=data.get(num,[r.choice(labels)for _ in range(53+num*12)])
        counts=Counter(seq)
        winner=counts.most_common(1)[0][0]
        return "\n".join(seq)+"\n",[len(counts),counts[winner],seq.index(winner),len(winner)]
    if name=="items":
        records=[]
        for i in range(0 if num==0 else 3*num+1):
            active=False if num==1 else True if num==2 else bool(r.getrandbits(1))
            val=-r.randint(1,50)if num==2 else r.randint(-99,99)
            label=r.choice(['𝄞','密度','"n":17','active','left/right','J','一 二'])
            pairs=[('label',label),('active',active),('n',val)]
            r.shuffle(pairs)
            records.append(dict(pairs))
        selected=[t["n"]for t in records if t["active"]]
        payload=json.dumps({"id":num,"items":records},ensure_ascii=num%2==0,indent=2 if num%3==0 else None)
        return payload+"\n",[len(selected),sum(selected),max(selected,default=0)]
    if name=="brackets":
        fixed=['a + b','())(','(())()','f("(((",(x))','"(\\")"()']
        blocks=['(',')','x + y','(()','\n','\t','"bad )"','"a\\")"','"\\\\"','q()','"(("']
        expression=fixed[num] if num<len(fixed) else "".join(r.choice(blocks)for _ in range(9+num*3))
        outside=re.sub(r'"(?:[^"\\]|\\.)*"','',expression,flags=re.S)
        assert '"' not in outside
        levels=list(accumulate((1 if ch=="("else -1 for ch in outside if ch in "()"),initial=0))
        return expression+"\n",[int(min(levels)>=0 and levels[-1]==0),max(levels),levels[-1]]
    if name=="fit":
        xs=r.sample(range(-60,61),2+num*6)
        ys=[r.randint(-400,400)for _ in xs]
        if num==1:ys=[11]*len(xs)
        n=len(xs)
        slope=Fraction(n*sum(i*j for i,j in zip(xs,ys))-sum(xs)*sum(ys),n*sum(i*i for i in xs)-sum(xs)**2)
        intercept=(sum(ys)-slope*sum(xs))/n
        error=sum((j-slope*i-intercept)**2 for i,j in zip(xs,ys))
        return csv(zip(xs,ys)),list(map(float,[slope,intercept,error]))
    if name=="gradient":
        mat=[[r.randint(-12,12)for _ in range(3+num)]for _ in range(3+num*2)]
        def diff(line):return [a-b for a,b in zip(line[2:],line)]
        dx=[diff(line)for line in mat[1:-1]]
        dy=list(zip(*[diff(line)for line in list(zip(*mat))[1:-1]]))
        vals=[x*x+y*y for rowx,rowy in zip(dx,dy)for x,y in zip(rowx,rowy)]
        return csv(mat),[sum(vals),max(vals),sum(i>100 for i in vals)]
    if name=="gram":
        mat=[[r.randint(-8,8)for _ in range(2+num%7)]for _ in range(3+num*2)]
        cols=list(zip(*mat))
        pairs={(i,j):sum(a*b for a,b in zip(x,y))for i,x in enumerate(cols)for j,y in enumerate(cols)}
        return csv(mat),[sum(v for (i,j),v in pairs.items()if i==j),
                         sum(v*v for v in pairs.values()),max(abs(v)for (i,j),v in pairs.items()if i!=j)]
    if name=="filter":
        data=[r.randrange(-1000,1000)/8 for _ in range(1+num*9)]
        def convolution(stop):
            return math.fsum(.25*x*.75**(stop-i-1)for i,x in enumerate(data[:stop]))
        seq=[convolution(n)for n in range(1,len(data)+1)]
        return csv([[value]for value in data]),[seq[-1],max(map(abs,seq)),math.fsum(y*y for y in seq)]
    if name=="routes":
        n=2+2*num
        g=[[0 if i==j else r.choice([-1]*3+[r.randint(0,20)])for j in range(n)]for i in range(n)]
        if num==0:g[0][1]=-1
        if num==1:g[0][1]=0;g[1][2]=0
        d=[[v if v>=0 else math.inf for v in row]for row in g]
        for k in range(n):
            d=[[min(d[i][j],d[i][k]+d[k][j])for j in range(n)]for i in range(n)]
        vals=[v for v in d[0] if math.isfinite(v)]
        return csv(g),[len(vals),sum(vals),max(vals)]
    if name=="distance":
        if num<4:x,y=[("",""),("","words"),("owl",""),("same","same")][num]
        else:x,y=("".join(r.choices("codingtest",k=length))for length in (4*num,3*num+1))
        return x+"\n"+y+"\n",[distance(x,y)]
    if name=="spans":
        rows=sorted((k,k+r.randint(1,12))for k in r.choices(range(-70,71),k=num*3+1))
        if num==1:rows=[(-3,0),(0,1),(1,2)]
        if num==2:rows=[(-5,1),(-5,9),(7,8),(15,88)]
        cells=sorted({k for a,b in rows for k in range(a,b)})
        lengths=[len(list(g))for _,g in groupby(enumerate(cells),lambda t:t[1]-t[0])]
        return csv(rows),[len(lengths),sum(lengths),max(lengths)]
    if name=="packing":
        pairs=[(r.randint(1,60),r.randint(0,100))for _ in range(1+num*2)]
        if num==0:pairs=[(41,100)]
        if num==1:pairs=[(12,4),(25,5),(37,8)]
        @lru_cache(maxsize=None)
        def best(k,room):
            if k==0:return 0
            w,v=pairs[k-1]
            return max(best(k-1,room),0 if w>room else v+best(k-1,room-w))
        return csv(pairs),[best(len(pairs),37)]
    raise ValueError(name)


def examples(root):
    index=[]
    for spec in TASKS:
        for phase in SETS:
            for num in range(10):
                name=spec["id"]
                text,expected=make(name,phase,num)
                path=root/name/phase/(str(num)+".txt")
                path.parent.mkdir(exist_ok=True,parents=True)
                path.write_bytes(text.encode())
                index.append(dict(task=name,phase=phase,case=num,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),expected=expected))
    return index

