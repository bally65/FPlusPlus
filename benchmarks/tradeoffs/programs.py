"""Construct the isolated F++ variants. These are test fixtures, not compiler code."""
from textwrap import indent

ABSTRACTION = ["materialized", "tensor", "lane2", "lane4", "lane8", "lane16", "lane32", "indexed", "generic", "callback", "list", "native"]
SPECIALIZATION = [1, 2, 4, 8, 16, 32, 64]
OBSERVATION = ["normal", "stats", "profile", "memory"]

HEADER = """n=int_arg(1)
rounds=int_arg(2)
base=int_arg(3)
assert n>=1 and n<=65536 and rounds>=2 and rounds<=256
assert base>=1 and base<=1024
setup=monotime()
data=f64(arange(n))
"""
EXTRA = {
    "generic": """def map_value[T: Real](x: T, factor: T, bias: T) -> T:
    return x*factor+bias

""",
    "callback": """def up(x: f64, bias: f64) -> f64:
    return x*f64(0.5)+bias

def down(x: f64, bias: f64) -> f64:
    return x*f64(0.5)-bias

def choose(flag: i64) -> fn[f64,f64,f64]:
    if flag:
        return up
    return down

""",
    "native": """unsafe extern def step(x: tensor[f64,1], y: f64) -> f64 = "manual_affine"

""",
}
PREP = {
    "list": """items=list[f64]()
for k in range(n):
    items.append(data[k])
""",
    "callback": "fun=choose(int_arg(4,1))\n",
}
EXPRESSION = {
    "indexed": "data[j]*f64(0.5)+bias",
    "list": "items[j]*f64(0.5)+bias",
    "generic": "map_value(data[j],f64(0.5),bias)",
    "callback": "fun(data[j],bias)",
}


def affine(name):
    src = EXTRA.get(name, "") + HEADER + PREP.get(name, "")
    if name in EXPRESSION:
        inner = "s=f64(0)\nfor j in range(n):\n    s=s+(" + EXPRESSION[name] + ")\n"
    elif name == "native":
        inner = "s=step(data,bias)\n"
    elif name == "materialized":
        inner = "scaled=data*f64(0.5)\ntemp=scaled+bias\ns=sum(temp)\n"
    elif name.startswith("lane"):
        width = int(name[4:])
        inner = f"s=sum(data*f64(0.5)+bias,lanes={width})\n"
    elif name == "tensor":
        inner = "s=sum(data*f64(0.5)+bias)\n"
    else:
        raise ValueError(name)
    src += """init_cost=monotime()-setup
bias=f64(base)
""" + inner + """first=s
start=monotime()
total=f64(0)
for k in range(rounds):
    bias=f64(base+i64(k))
""" + indent(inner, "    ") + """    total=total+s
elapsed=monotime()-start
print("result",init_cost,elapsed,first,total)
"""
    return src


def versions(count):
    if count not in SPECIALIZATION:
        raise ValueError(count)
    src = """interface Rate:
    factor: f64

def compute[T: Rate](p: T, x: f64, b: f64) -> f64:
    return (x+b)*p.factor

"""
    for i in range(count):
        src += f"struct Kind{i}:\n    factor: f64\n"
    src += """n=int_arg(1)
rounds=int_arg(2)
base=int_arg(3)
setup=monotime()
"""
    for i in range(64):
        src += f"p{i}=Kind{i%count}(f64(i64({i+1}))*f64(0.5))\n"
    src += """init_cost=monotime()-setup
start=monotime()
total=f64(0)
for k in range(rounds):
    x=f64(base+i64(k))
    part=f64(0)
"""
    for i in range(64):
        src += f"    part=part+compute(p{i},x,f64({i}))\n"
    return src + """    total=total+part
elapsed=monotime()-start
print("result",init_cost,elapsed,f64(n),total)
"""
