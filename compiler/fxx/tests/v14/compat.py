#!/usr/bin/env python3
"""Test source migration, machine-readable diagnostics, and private-prefix upgrade."""
import argparse,json,os,subprocess as sp,tempfile,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[4]

def command(*args,success=True,env=None):
    r=sp.run(args,env=env,text=True,capture_output=True)
    if (r.returncode==0)!=success:raise AssertionError((args,r.returncode,r.stdout,r.stderr))
    return r

def main(d,previous):
    driver=root/'fpp'
    simple=d/'source.fplus'
    simple.write_text('print(f64(-0.995))\n')
    new=d/'default.fplus'
    keep=d/'legacy.fplus'
    command(driver,"migrate",simple,"-o",new)
    command(driver,"migrate",simple,"-o",keep,"--preserve-1.3")
    sample=float(command(driver,"run",new).stdout)
    old=float(command(driver,"run",keep).stdout)
    assert old==-0.99500000476837158 and sample==-0.995
    if previous:
        env={**os.environ,'FPLUS_BUILD_DIR':str(d/'oldfront')}
        assert float(command(previous/'fpp',"run",simple,env=env).stdout)==old
        print("original 1.3 output exactly reproduced")
    print("default",sample,"compatibility",old)
    text=d/'UTF-8 source.fplus'
    raw="""# f64(-9.0)
name="f64(-1.0)"
word='a''f64(-3.0)'
x = f64( - 1.23456E-014 )
y = f64(-1.0 + 0.5)
z = f64(-.625)
assert 1
"""
    text.write_text(raw)
    converted=d/'converted.fplus'
    command(driver,"migrate",text,"-o",converted)
    expected=raw.replace("f64( - 1.23456E-014 )","(-f64(1.23456E-014))").replace("f64(-.625)","(-f64(.625))")
    assert converted.read_text()==expected and text.read_text()==raw
    again=d/'again.fplus'
    command(driver,"migrate",converted,"-o",again)
    assert again.read_bytes()==converted.read_bytes()
    command(driver,"migrate",converted,"-o",text,success=False)
    assert text.read_text()==raw
    bad=d/'語法 "test".fplus'
    reject=d/'absent.fplus'
    for code,source in [(1101,"print(missing)"),(1102,"print(unknown(1))"),(1201,"print(i8(1)+1.2)"),
                        (1302,"from no_such_module import f"),(1401,'unsafe extern def bad() -> i32 = "1-bad"')]:
        bad.write_text(source+"\n")
        record=json.loads(command(driver,"check",bad,"--diagnostics=json",success=False).stderr)[0]
        assert record['line']==1 and record['byte_column']>=1 and record['file']==str(bad.resolve())
        assert record['code']=='FPP'+str(code),record
    command(driver,"migrate",bad,"-o",reject,success=False)
    assert not reject.exists()
    assert json.loads(command(driver,"check",simple,"--diagnostics=json").stdout)==[]
    print("PASS string and comment shielding, idempotence, no overwrite, invalid input, 5 diagnostic codes")
    prefix=d/"install dir"
    env={**os.environ,"XDG_CACHE_HOME":str(d/'owned cache')}
    env.pop('FPLUS_BUILD_DIR',None)
    command((previous or root)/"install.sh","--prefix",prefix,env=env)
    installed=prefix/'bin/fpp'
    before=command(installed,"--version",env=env).stdout
    slot=prefix/'lib/fplusplus'
    sentinel=slot/'user-note'
    sentinel.write_text("keep")
    command(root/"install.sh","--upgrade","--prefix",prefix,env=env,success=False)
    assert sentinel.read_text()=="keep"
    sentinel.unlink()
    command(root/"install.sh","--upgrade","--prefix",prefix,env=env)
    backups=list((prefix/'lib').glob(".fpp-backup.*/fplusplus/fpp"))
    assert len(backups)==1
    assert command(backups[0],"--version",env=env).stdout==before
    assert '1.4' in command(installed,"--version",env=env).stdout
    command(installed,"migrate",simple,"-o",d/"new-copy.fplus",env=env)
    assert (d/"new-copy.fplus").read_bytes()==new.read_bytes()
    assert float(command(installed,"run",simple,"--incremental",env=env).stdout)==sample
    command(root/"uninstall.sh","--prefix",prefix,env=env)
    assert not installed.exists() and backups[0].exists()
    print("PASS staged upgrade from",before.strip(),"with backup; preservation, installed tools, incremental cache and uninstall")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--previous",type=Path)
    options=parser.parse_args()
    with tempfile.TemporaryDirectory()as temp:main(Path(temp),options.previous)
