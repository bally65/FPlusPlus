"""Exercise detached release verification and tamper detection on a local fixture."""
import argparse
import csv
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from attest import generate,unpack,verify,ssl,identity
from publisher import statement, check_signature
from inventory import checksum,inventory
from validate import inspect

ROOT=Path(__file__).resolve().parents[2]


def must_fail(reason,fn):
    try:fn()
    except (ValueError,KeyError):
        print("PASS rejected",reason)
        return
    raise AssertionError(reason)


def publisher_checks(folder,output,pin):
    # Independent temporary fixture. No owner key is requested or retained.
    private=folder/"fixture.pem"
    public=folder/"fixture.pub"
    request=folder/"request.json"
    signature=folder/"publisher.sig"
    ssl("genpkey","-algorithm","ED25519","-out",private)
    ssl("pkey","-in",private,"-pubout","-out",public)
    publisher=identity(public)
    request.write_bytes(statement(output,pin))
    signature.write_bytes(ssl("pkeyutl","-sign","-rawin","-inkey",private,"-in",request))
    private.unlink()
    if check_signature(output,public,signature,publisher)!=pin:raise ValueError("preview pin")
    must_fail("incorrect publisher pin",lambda:check_signature(output,public,signature,pin))
    first=folder/"preview.pub"
    first.write_bytes(unpack(output)["preview.pem"])
    must_fail("publisher identical to preview",lambda:check_signature(output,first,signature,pin))
    changed=folder/"changed-evidence.zip"
    changed.write_bytes(output.read_bytes()+b"x")
    must_fail("publisher signature for different evidence",lambda:check_signature(changed,public,signature,publisher))
    data=signature.read_bytes()
    signature.write_bytes(bytes([data[0]^1])+data[1:])
    must_fail("modified publisher signature",lambda:check_signature(output,public,signature,publisher))
    signature.write_bytes(data[:-1])
    must_fail("truncated publisher signature",lambda:check_signature(output,public,signature,publisher))
    signature.write_bytes(data)
    public.write_bytes(public.read_bytes()*2)
    must_fail("multiple publisher keys",lambda:check_signature(output,public,signature,publisher))
    print("PASS offline publisher test fixture and six independent negative controls")


def test(folder,schema):
    table="tools/release/dependencies.tsv"
    files=[r["evidence"]for r in csv.DictReader((ROOT/table).open(),delimiter="\t")]
    files+=["benchmarks/service/rust/Cargo.lock","research/spectra/requirements.txt",table,
            "tools/release/attest.py","LICENSE","THIRD_PARTY_NOTICES.md"]
    data={name:(ROOT/name).read_bytes() for name in sorted(set(files))}
    text="".join(checksum(v)+"  "+k+"\n"for k,v in data.items())
    data["MANIFEST.sha256"]=text.encode()
    src=folder/"local-example.zip"
    patch=folder/"local-example.patch"
    patch.write_text("local verification test only\n")
    with ZipFile(src,"x")as z:
        for name,raw in data.items():z.writestr("local-example/"+name,raw)
    output=folder/"local-checks.zip"
    epoch=1704067200
    key=generate(src,patch,output,[],epoch)
    doc=verify(output,key)
    if doc!=inventory(src,epoch):raise ValueError("inventory is not reproducible")
    inspect(doc,src,schema)
    publisher_checks(folder,output,key)
    wrong=("1"if key[0]=="0"else "0")+key[1:]
    must_fail("wrong public key",lambda:verify(output,wrong))
    before=patch.read_bytes()
    patch.write_bytes(before+b"x")
    must_fail("changed patch",lambda:verify(output,key))
    patch.write_bytes(before)
    before=src.read_bytes()
    src.write_bytes(before+b"x")
    must_fail("changed ZIP",lambda:verify(output,key))
    src.write_bytes(before)
    parts=unpack(output)
    for name in ["snapshot.json","snapshot.sig","source.spdx.json"]:
        bad=folder/("bad-"+name+".zip")
        with ZipFile(bad,"x")as z:
            for path,value in parts.items():
                if name==path:value=bytes([value[0]^1])+value[1:]
                z.writestr(path,value)
        must_fail("modified "+name,lambda:verify(bad,key))
    with ZipFile(src,"a")as z:z.writestr("local-example/unlisted",b"extra")
    must_fail("unlisted file",lambda:inventory(src,epoch))
    print("PASS reproducible source inventory and seven negative controls")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--schema",type=Path)
    opts=ap.parse_args()
    with TemporaryDirectory(prefix="F++ signature ")as temp:
        test(Path(temp),opts.schema)
