"""Construct small typed F++ programs together with independent expected values."""
import math
import operator
import random
import textwrap

OPS={"+":operator.add,"-":operator.sub,"*":operator.mul,"//":operator.floordiv,
     "%":operator.mod,"bit_xor":operator.xor,"bit_and":operator.and_,"bit_or":operator.or_,
     "min":min,"max":max}


def integer(r,d,x):
    if d<=0 or r.random()<.18:
        if r.random()<.5:return "x",x
        v=r.randint(-200,200)
        return f"i64({v})",v
    a,u=integer(r,d-1,x)
    op=r.choice(tuple(OPS))
    if op in ("//","%"):
        v=r.choice([-17,-9,-4,-3,2,3,11,17])
        b=f"i64({v})"
    else:
        b,v=integer(r,d-1,x)
    value=OPS[op](u,v)
    if abs(value)>10**11:
        value=u%97
        return f"({a}%i64(97))",value
    if op.isidentifier():return f"{op}({a},{b})",value
    return "("+a+op+b+")",value


def expression(seed):
    r=random.Random(374521+seed)
    x=r.randint(-100,100)
    expr,value=integer(r,r.randint(2,5),x)
    return x,expr,value


def valid(seed):
    r=random.Random(720702+seed)
    n=r.randint(1,37)
    x,expr,expected=expression(seed)
    kind=seed%10
    name=f"result{seed}"
    header=f"x=i64({x})\n{name}={expr}\nassert {name}==i64({expected})\n"
    if kind==0:
        body=f"assert x==i64({x}) or i64(1)//i64(0)==0\n"
    elif kind==1:
        values="".join(r.choices(["a","A","3","水","🍏","é","Ω","界"],k=n))
        i=r.randrange(n)
        body=f's="{values}"\nassert s[{i}]=="{values[i]}" and ord(s[{i}])=={ord(values[i])}\n'
    elif kind==2:
        data=[r.randint(-700,700) for _ in range(n)]
        body="v=list[i64]()\n"+"".join(f"v.append(i64({v}))\n"for v in data)
        body+=f"p=v\np[0]=i64(800)\nassert v[0]=={data[0]} and len(p)=={n}\n"
    elif kind==3:
        body=f"count=i64(0)\nfor j in range(i64({n})):\n    if j<2:\n        continue\n    count=count+i64(j)\n"
        body+=f"assert count=={sum(range(2,n))}\n"
    elif kind==4:
        h=r.randint(1,15)
        body=f"t=reshape(f64(arange(i64({h*n}))),{h},{n})\nassert t[{h-1},{n-1}]=={h*n-1}\n"
    elif kind==5:
        base=r.randint(-15,15)
        function=f"def val{seed}(a: i64) -> i64:\n    if a<=0:\n        return {base}\n    return a+val{seed}(a-1)\n"
        header=function+header
        body=f"assert val{seed}({n})=={base+n*(n+1)//2}\n"
    elif kind==6:
        header=f"struct V{seed}:\n    first: i64\n    tag: str\n"+header
        body=f'pair=V{seed}(x,"k{seed}")\nassert pair.first==x and pair.tag=="k{seed}"\n'
    elif kind==7:
        body=f'seen=dict[str,i64]()\nseen["k{n}"]=x\nassert has(seen,"k{n}") and seen["k{n}"]==x\n'
    elif kind==8:
        header=f"def identity{seed}[T: Number](a: T) -> T:\n    return a\n"+header
        body=f"assert identity{seed}(x)==x and identity{seed}(f64({n}))=={n}\n"
    else:
        body=f"xpos=u32({n})\nassert bit_and(xpos,u32(15))==u32({n&15})\n"
    return header+body+f'print("ok{seed}")\n'


def invalid(seed):
    x,expr,_=expression(seed)
    prefix=f"x=i64({x})\n"
    cases=[("unclosed",prefix+f"print({expr}\n"),
           ("unknown",prefix+f"print(missing{seed}+{expr})\n"),
           ("parameter",f"def z{seed}(a: i64, a: i64) -> i64:\n    return a\nprint(1)\n"),
           ("arity",f"def inc{seed}(a: i64) -> i64:\n    return a+1\nprint(inc{seed}(1,2))\n"),
           ("wrong_rank",prefix+f"print(reshape(arange(6),2,4)) # {seed}\n"),
           ("return_type",f'def str{seed}(x: i64) -> i64:\n    return "oops"\nprint(1)\n'),
           ("unsigned",prefix+f"print(u8({256+seed}))\n"),
           ("uninitialized",prefix+f"if x>0:\n    only{seed}=x\nprint(only{seed})\n"),
           ("loop_control",prefix+"break\n"),
           ("bad_module",f"from not_present{seed} import sample\nprint(0)\n")]
    return cases[seed%len(cases)]
