"""Build a private registry and exercise conflicts, pinning and integrity."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import hashlib
import shutil
import random
import subprocess as sp
import sys

ROOT=Path(__file__).resolve().parents[4]
FPP=ROOT/"fpp"
license_text=(ROOT/"LICENSE").read_text()
build="--build"in sys.argv
def command(*args,fail=None,cwd=None,env=None):
    r=sp.run([FPP,*args],cwd=cwd,env=env,text=True,capture_output=True,timeout=120)
    if fail is not None:
        if r.returncode<=0 or fail not in r.stderr:
            raise AssertionError((args,fail,r))
    elif r.returncode:
        raise AssertionError((args,r))
    return r.stdout


with TemporaryDirectory(prefix="fpp 套件 ' $ ") as tmp:
    d=Path(tmp)
    reg=d/"catalog"
    app=d/"root"
    app.mkdir()
    def add(package,version,body,require=(),module=None,fail=None):
        module=module or package
        src=d/(package+version)
        src.mkdir(exist_ok=True)
        manifest=f"package {package} {version}\nlicense MIT\nmodule {module}\n"
        manifest+="".join("require "+decl+"\n" for decl in require)
        (src/"fpp.pkg").write_text(manifest)
        (src/"LICENSE").write_text(license_text)
        (src/(module+".fplus")).write_text(body+"\n")
        result=command("pack",src,"--registry",reg,fail=fail)
        if fail is None:
            archive=reg/(package+"-"+version+".fpk")
            assert archive.name==result.strip()
            return archive
    def project(*req):
        (app/"fpp.pkg").write_text("package demo 1.0.0\nlicense MIT\n"+"".join("require "+s+"\n" for s in req))
    def lock(registry=reg,fail=None):
        return command("lock",app,"--registry",registry,"--update",fail=fail)
    basic="def step(x: i64) -> i64:\n    return x+"
    common=add("common","1.4.7",basic+"1")
    add("common","1.5.0",basic+"9")
    newer=add("common","2.0.0",basic+"3")
    bridge="from common import step\ndef wrap(x: i64) -> i64:\n    return step(x)"
    add("alpha","1.2.0",bridge,["common ^1.2.0"])
    add("alpha","1.3.0",bridge,["common ^2.0.0"])
    add("beta","1.1.0",bridge,["common >=1.3.0,<1.5.0"])
    project("alpha ^1.0.0","beta ~1.1.0")
    (app/"main.fplus").write_text("import alpha as a\nimport beta as b\nprint(a.wrap(b.wrap(i64(40))))\n")
    print(lock().strip())
    pinned=(app/"fpp.lock").read_text()
    assert "use alpha 1.2.0 " in pinned and "use common 1.4.7 " in pinned
    assert hashlib.sha256(common.read_bytes()).hexdigest() in pinned
    assert len(list((app/".fpp/store").glob("*.fpk")))==3
    assert "common 1.4.7 MIT" in command("verify",app)
    add("common","1.4.7",basic+"1")
    add("common","1.4.7",basic+"7",fail="immutable")
    # Force catalog order changes in the Fortran solver's input, separately
    # from the deterministic shell glob used by the command-line client.
    pkg=Path(command("compiler-path","fpp-package").rstrip("\n"))
    trial_names=[q.name for q in reg.glob("*.fpk")]
    rng=random.Random(77)
    for i in range(10):
        rng.shuffle(trial_names)
        stage=d/f"order-{i}"
        stage.mkdir()
        (stage/"catalog").write_text("\n".join(trial_names)+"\n")
        r=sp.run([pkg,"lock",app,stage,reg,stage/"catalog"],capture_output=True,check=True)
        assert (stage/"fpp.lock").read_text()==pinned
    print("PASS conflict backtracking, immutable versions, 10 input orders")
    add("common","1.4.8",basic+"4")
    command("lock",app,"--registry",reg,fail="lock would change")
    assert (app/"fpp.lock").read_text()==pinned
    copy=d/"copied"
    copy.mkdir()
    for name in ["main.fplus","fpp.pkg","fpp.lock"]:
        shutil.copyfile(app/name,copy/name)
    command("vendor",copy,"--registry",reg)
    assert (copy/"fpp.lock").read_text()==pinned
    reg.rename(d/"removed")
    for root in (app,copy):
        assert "common 1.4.7 " in command("verify",root,"--offline")
    if build:
        exes=[]
        for i in range(10):
            src=(app,copy)[i%2]
            binary=src/("result"+str(i))
            command("build","--locked","--offline","--cpu","-o",binary,cwd=src)
            assert sp.check_output([binary],text=True).strip()=="42"
            exes.append(hashlib.sha256(binary.read_bytes()).hexdigest())
        print("BINARIES",len(set(exes)),exes[0])
        assert len(set(exes))==1
        assert command("run",copy/"main.fplus","--locked","--incremental").strip()=="42"
        print("PASS 10 identical offline builds, two paths, one incremental build")
    (d/"removed").rename(reg)
    stored=copy/".fpp/store"/(hashlib.sha256(common.read_bytes()).hexdigest()+".fpk")
    clean=stored.read_bytes()
    for candidate in (clean[:-1],clean+b"x",b"!" + clean[1:]):
        stored.write_bytes(candidate)
        command("verify",copy,fail="checksum mismatch")
    stored.write_bytes(clean)
    stored.unlink()
    stored.symlink_to(common)
    command("verify",copy,fail="regular file")
    stored.unlink()
    command("vendor",copy,"--registry",reg)
    (copy/"common.fplus").write_text("def unexpected(x):\n    return x\n")
    command("verify",copy,fail="module name already exists")
    (copy/"common.fplus").unlink()
    (copy/"fpp.lock").write_text(pinned+pinned.splitlines()[-1]+"\n")
    command("verify",copy,fail="duplicate release")
    (copy/"fpp.lock").write_text(pinned)
    (copy/"fpp.pkg").write_text((app/"fpp.pkg").read_text()+"# changed\n")
    command("verify",copy,fail="manifest has changed")
    lock()
    assert "use common 1.4.8 " in (app/"fpp.lock").read_text()
    print("PASS exact restore without upgrades, 7 integrity rejections, explicit update")
    add("left","1.0.0",basic+"1",["right *"])
    add("right","1.0.0",basic+"1",["left *"])
    original=(app/"fpp.lock").read_bytes()
    project("left *")
    lock(fail="cycle")
    assert (app/"fpp.lock").read_bytes()==original
    project("absent >=1.0.0")
    lock(fail="no compatible release")
    for bad in ["x","1.2","00.2.0","^3.0.0,","0..1",">=1.0.0,,<2.0.0","../oops","1.3.0-rc","1.2.3.0"]:
        project("alpha "+bad)
        lock(fail="package error")
    for v in ["0.0.2","0.0.3","0.1.9","0.2.7"]:
        add("tiny",v,basic+"0")
    for rule,tag in [("^0.0.2","0.0.2"),("^0.1.0","0.1.9"),("~0.0.2","0.0.3"),("*","0.2.7")]:
        project("tiny "+rule)
        lock()
        assert "use tiny "+tag+" " in (app/"fpp.lock").read_text()
    print("PASS cycles, missing dependencies, 9 invalid ranges, 4 pre-1.0 rules")
    p=d/"input"
    for n in [0,1,3,55,56,63,64,65,71,119,120,127,128,129,511,2048,1000000]:
        content=(bytes(range(256))*(n//256+1))[:n]
        p.write_bytes(content)
        assert sp.check_output([pkg,"hash",p],text=True).strip()==hashlib.sha256(content).hexdigest()
    print("PASS 17 SHA-256 comparisons")
