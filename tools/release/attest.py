"""Detached Ed25519 checks for a local preview. No repository credentials are used."""
import argparse
import io
import json
from pathlib import Path
import os
import re
import subprocess as sp
import tempfile
import time
import zipfile

from inventory import checksum,encode,inventory,load_archive

OPENSSL=os.environ.get("FPP_OPENSSL","openssl")
NAMES={"snapshot.json","snapshot.sig","preview.pem","source.spdx.json"}


def ssl(*args,data=None):
    p=sp.run([OPENSSL,*args],input=data,capture_output=True,timeout=30)
    if p.returncode:raise ValueError("OpenSSL failed: "+p.stderr.decode(errors="replace")[:400])
    return p.stdout


def identity(public):
    return checksum(ssl("pkey","-pubin","-in",public,"-outform","DER"))


def file_record(path,kind):
    if path.is_symlink()or not path.is_file():raise ValueError("expected a regular file")
    if any(c in path.name for c in ("\n","\r","\\","/")):raise ValueError("invalid filename")
    return dict(role=kind,name=path.name,sha256=checksum(path.read_bytes()),size=path.stat().st_size)


def generate(archive,patch,package,extras,epoch):
    label,_=load_archive(archive)
    if label!=archive.stem or patch.stem!=archive.stem:raise ValueError("archive and patch labels differ")
    doc=inventory(archive,epoch)
    contents=encode(doc)
    subjects=[file_record(archive,"source"),file_record(patch,"patch")]
    subjects.extend(file_record(extra,"companion")for extra in extras)
    if len({q["name"]for q in subjects})!=len(subjects):raise ValueError("ambiguous subjects")
    if not all(path.resolve().parent==package.resolve().parent for path in [archive,patch,*extras]):
        raise ValueError("keep artifacts next to the evidence ZIP")
    with tempfile.TemporaryDirectory(prefix="fpp private preview ")as tmp:
        folder=Path(tmp)
        key=folder/"ephemeral.pem"
        public=folder/"preview.pem"
        ssl("genpkey","-algorithm","ED25519","-out",key)
        ssl("pkey","-in",key,"-pubout","-out",public)
        fingerprint=identity(public)
        payload=dict(format="fpp-local-preview-v1",key_use="temporary local verification, no author identity",
                     algorithm="Ed25519",public_key_sha256=fingerprint,created_epoch=epoch,
                     inventory_sha256=checksum(contents),subjects=subjects)
        data=encode(payload)
        file=folder/"snapshot.json"
        file.write_bytes(data)
        signature=ssl("pkeyutl","-sign","-rawin","-inkey",key,"-in",file)
        key.unlink()
        with zipfile.ZipFile(package,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6)as z:
            z.writestr("source.spdx.json",contents)
            z.writestr("snapshot.json",data)
            z.writestr("snapshot.sig",signature)
            z.writestr("preview.pem",public.read_bytes())
    verify(package,fingerprint)
    return fingerprint


def unpack(package):
    with zipfile.ZipFile(package)as z:
        if len(z.infolist())!=len(NAMES)or set(z.namelist())!=NAMES:
            raise ValueError("unexpected evidence contents")
        if any(e.file_size>128*1024*1024 for e in z.infolist()):raise ValueError("unexpected evidence size")
        return {name:z.read(name)for name in NAMES}


def verify(package,fingerprint):
    if not re.fullmatch(r"[a-fA-F0-9]{64}",fingerprint):
        raise ValueError("supply the expected SHA-256 fingerprint of the public key")
    source=unpack(package)
    with tempfile.TemporaryDirectory(prefix="fpp verify ")as tmp:
        root=Path(tmp)
        for name in ("snapshot.json","snapshot.sig","preview.pem"):
            (root/name).write_bytes(source[name])
        public=root/"preview.pem"
        if identity(public)!=fingerprint.lower():raise ValueError("unexpected public key")
        ssl("pkeyutl","-verify","-rawin","-pubin","-inkey",public,"-sigfile",root/"snapshot.sig","-in",root/"snapshot.json")
    report=json.loads(source["snapshot.json"])
    if report["format"]!="fpp-local-preview-v1"or report["algorithm"]!="Ed25519":raise ValueError("unknown record format")
    if report["public_key_sha256"]!=fingerprint.lower():raise ValueError("embedded key fingerprint mismatch")
    if report["inventory_sha256"]!=checksum(source["source.spdx.json"]):raise ValueError("inventory digest mismatch")
    subjects=report["subjects"]
    if len({x["name"]for x in subjects})!=len(subjects):raise ValueError("ambiguous files")
    roles=[x["role"]for x in subjects]
    if roles.count("source")!=1 or roles.count("patch")!=1:raise ValueError("missing source or patch")
    for item in subjects:
        name=item["name"]
        if not name or name in (".","..") or Path(name).name!=name or "\\"in name:
            raise ValueError("invalid subject name")
        path=package.parent/name
        if item!=file_record(path,item["role"]):raise ValueError("artifact digest mismatch: "+name)
        if item["role"]=="source":load_archive(path)
    return json.loads(source["source.spdx.json"])


def main():
    parser=argparse.ArgumentParser()
    mode=parser.add_subparsers(dest="action",required=True)
    create=mode.add_parser("create")
    create.add_argument("archive",type=Path)
    create.add_argument("patch",type=Path)
    create.add_argument("package",type=Path)
    create.add_argument("--include",type=Path,nargs="*",default=[])
    check=mode.add_parser("verify")
    check.add_argument("package",type=Path)
    check.add_argument("--fingerprint",required=True)
    args=parser.parse_args()
    if args.action=="create":
        key=generate(args.archive,args.patch,args.package,args.include,int(time.time()))
        print("temporary public key SHA-256",key)
        print("Keep this fingerprint separately from the supplied archive.")
    else:
        doc=verify(args.package,args.fingerprint)
        print("verified signature, artifact contents and source manifest",len(doc["files"]),"files")


if __name__=="__main__":main()
