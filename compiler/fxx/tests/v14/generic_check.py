#!/usr/bin/env python3
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess as sp, os, re, sys

driver=Path(__file__).resolve().parents[4]/"fpp"
suite=Path(__file__).resolve().parent
negative = [
  ("def bad[T](x: i64) -> T:\n    return x\n","cannot infer T"),
  ("def bad[T,T](x: T) -> T:\n    return x\n","duplicate type parameter"),
  ("def bad[int: NoSuch](x: int) -> int:\n    return x\n","unknown interface"),
  ("def bad[T](x: T) -> T:\n    return missing\n","undefined variable"),
  ("def bad[T: Real](x: T) -> T:\n    return x\nprint(bad(i32(1)))","expected a Real"),
  ("def bad[T: Number](x: T) -> T:\n    return x\nprint(bad('1'))","expected a Number"),
  ("def bad[T: Integer](x: T) -> T:\n    return x\nprint(bad(1.5))","expected an Integer"),
  ("def bad[T](x: T,y: T) -> T:\n    return y\nprint(bad(i64(1),i8(2)))","conflicting types"),
  ("def bad[T](x: list[T]) -> T:\n    return x[0]\nprint(bad(1))","expected a generic list"),
  ("def bad[T](x: tensor[T,2]) -> T:\n    return x[0,0]\nprint(bad(ones(3)))","generic tensor rank"),
  ("interface Tag:\n    x: i64\nfoo=Tag(1)","interface cannot be constructed"),
  ("interface Tag:\n    x: i64\ndef bad(u: Tag) -> i64:\n    return u.x","use interface as"),
  ("import json as h\nimport json as h","duplicate module alias"),
  ("import json as h\nh=2","name reserved by module"),
  ("import json as h\nprint(h.missing(1))","no declaration h::missing"),
  ("import json as lib\nprint(json_parse(1))","unknown function"),
  ("from json import json_parse as read, json_quote as read","duplicate function"),
]
contract="""interface Tag:
    x: i64
def read[T: Tag](item: T) -> i64:
    return item.x
"""
negative.extend([(contract+"struct Foo:\n    y: i64\nprint(read(Foo(1)))","no member x"),
                 (contract+"struct Foo:\n    x: f64\nprint(read(Foo(1)))","interface field type mismatch")])

def go(d):
    for index,(src,diagnostic)in enumerate(negative):
        f=d/f"wrong{index}.fplus"
        f.write_text(src+"\n")
        r=sp.run([driver,"check",f],text=True,capture_output=True)
        assert r.returncode and diagnostic in r.stderr and f.name in r.stderr,(index,r)
    print("rejected",len(negative),"invalid contracts and imports",flush=True)
    (d/"unit.fplus").write_text("def identity[T](x: T) -> T:\n    return x\n")
    f=d/"main.fplus"
    source='import unit as a\nfrom unit import identity as b\n'
    source+=''.join(f"assert a.identity(i64({i}))==b(i64({i}))\n" for i in range(256))
    f.write_text(source)
    env={**os.environ,'FPP_MAX_SPECIALIZATIONS':'1'}
    r=sp.run([driver,"run",f,"--stats"],env=env,text=True,capture_output=True,check=True)
    assert "procedures=1 " in r.stderr,r.stderr
    print("512 generic calls reused one native specialization",flush=True)
    f.write_text(source+'assert b("x")=="x"\n')
    r=sp.run([driver,"check",f],env=env,capture_output=True,text=True)
    assert r.returncode and "FPP_MAX_SPECIALIZATIONS" in r.stderr
    print("specialization cap diagnosed",flush=True)
    # Grow the procedure queue while compiling typed procedure bodies.
    f.write_text('import unit\n'+''.join(f"struct T{i}:\n    v: i64\ndef get{i}(x: T{i}) -> i64:\n    return unit.identity(x).v\n" for i in range(68))+
        ''.join(f"assert get{i}(T{i}({i}))=={i}\n" for i in range(68)))
    for backend in sys.argv[1:] or ["debug","cpu","llvm"]:
        sp.run([driver,"run",f,"--"+backend],check=True)
        sp.run([driver,"run",suite/"generic.fplus","--"+backend],check=True)
        print(backend,"68 record types, 136 procedures, 2-level imports and recursion passed",flush=True)
if __name__=="__main__":
    with TemporaryDirectory()as t:go(Path(t))
