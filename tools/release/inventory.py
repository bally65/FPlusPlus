"""Create an SPDX 2.3 source inventory for a verified F++ preview ZIP."""
import argparse
import csv
from datetime import datetime,timezone
import hashlib
import io
import json
import os
from pathlib import Path,PurePosixPath
import re
import tomllib
import uuid
import zipfile


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def legacy_digest(data):
    # SPDX 2.3 package verification codes mandate this additional field.
    # Actual release integrity checks always use SHA-256.
    return hashlib.sha1(data,usedforsecurity=False).hexdigest()


def load_archive(archive, index="MANIFEST.sha256"):
    files={}
    names=set()
    total=0
    top=None
    with zipfile.ZipFile(archive)as source:
        for item in source.infolist():
            name=item.filename
            if item.is_dir():continue
            path=PurePosixPath(name)
            if path.is_absolute()or any(s in (".","..","")for s in name.split("/"))or len(path.parts)<2:
                raise ValueError("expected one source root and relative paths")
            if "\\"in name or any(ord(c)<32 for c in name) or (item.external_attr>>16)&0o170000==0o120000:
                raise ValueError("expected plain files with portable names")
            if name.casefold()in names:raise ValueError("duplicate or case-dependent path")
            names.add(name.casefold())
            if top is None:top=path.parts[0]
            if path.parts[0]!=top:raise ValueError("mixed source roots")
            total+=item.file_size
            if total>512*1024**2:raise ValueError("source archive exceeds input budget")
            files["/".join(path.parts[1:])]=source.read(item)
    if index not in files:raise ValueError("missing source manifest")
    allowed={}
    for line in files[index].decode().splitlines():
        sha,sep,name=line.partition("  ")
        if not sep or not re.fullmatch("[0-9a-f]{64}",sha)or name in allowed:
            raise ValueError("invalid manifest entry")
        allowed[name]=sha
    if set(files)!={index,*allowed}:raise ValueError("file set differs from source manifest")
    for name,key in allowed.items():
        if checksum(files[name])!=key:raise ValueError("mismatched file "+name)
    return top,files


def file_type(path):
    ext=PurePosixPath(path).suffix.lower()
    if ext in {".f90",".inc",".h",".hpp",".c",".cpp",".cc",".m",".mm",".fplus",".fxx",".sh",".py",
               ".go",".rs",".command",".mjs",".js",".metal",".swift",".ps1",".bat",".cmd",".zsh",".s",".ld"}:
        return "SOURCE"
    if PurePosixPath(path).name in {"fpp","fgpu","fxx","Makefile"}:return "SOURCE"
    if ext in (".md",".html",".rst",".txt"):return "DOCUMENTATION"
    if ext in (".png",".svg",".jpg"):return "IMAGE"
    return "OTHER"


def inventory(archive,epoch):
    label,source=load_archive(archive)
    top="SPDXRef-FPlusPlus"
    root="SPDXRef-DOCUMENT"
    links=[]
    def relate(a,relationship,b):
        links.append({"spdxElementId":a,"relationshipType":relationship,"relatedSpdxElement":b})
    relate(root,"DESCRIBES",top)
    files=[]
    for i,(name,data) in enumerate(sorted(source.items()),1):
        ident=f"SPDXRef-File-{i:05}"
        files.append(dict(SPDXID=ident,fileName="./"+name,fileTypes=[file_type(name)],
                     licenseConcluded="NOASSERTION",licenseInfoInFiles=["NOASSERTION"],copyrightText="NOASSERTION",
                     checksums=[dict(algorithm="SHA1",checksumValue=legacy_digest(data)),
                                dict(algorithm="SHA256",checksumValue=checksum(data))]))
        relate(top,"CONTAINS",ident)
    code=legacy_digest("".join(sorted(legacy_digest(s) for s in source.values())).encode("ascii"))
    sha=checksum(archive.read_bytes())
    project=dict(SPDXID=top,name="FPlusPlus",versionInfo=label.removeprefix("FPlusPlus-"),
                 downloadLocation="NOASSERTION",supplier="NOASSERTION",filesAnalyzed=True,
                 packageFileName=archive.name,primaryPackagePurpose="SOURCE",
                 licenseDeclared="MIT",licenseConcluded="NOASSERTION",licenseInfoFromFiles=["NOASSERTION"],
                 checksums=[dict(algorithm="SHA256",checksumValue=sha)],copyrightText="NOASSERTION",
                 packageVerificationCode=dict(packageVerificationCodeValue=code),
                 sourceInfo="Local preview derived from bally65/FPlusPlus. See LICENSE and THIRD_PARTY_NOTICES.md.")
    packages=[project]
    def add(name,url,description,version=None,sha256=None,purl=None):
        ident="SPDXRef-Package-"+str(len(packages))
        component=dict(SPDXID=ident,name=name,downloadLocation=url,filesAnalyzed=False,
                       licenseConcluded="NOASSERTION",licenseDeclared="NOASSERTION",copyrightText="NOASSERTION",
                       comment=description)
        if version is not None:component["versionInfo"]=version
        if sha256:component["checksums"]=[dict(algorithm="SHA256",checksumValue=sha256)]
        if purl:component["externalRefs"]=[dict(referenceCategory="PACKAGE-MANAGER",referenceType="purl",referenceLocator=purl)]
        packages.append(component)
        return ident
    table=source["tools/release/dependencies.tsv"].decode()
    entries=list(csv.DictReader(io.StringIO(table),delimiter="\t"))
    third_party={}
    for item in entries:
        path=item["evidence"]
        if path not in source:raise ValueError("missing dependency evidence "+path)
        note=item["usage"]+". Evidence in "+path
        extra={}
        if item["name"]=="Libxc":
            extra["version"]="7.2.1"
            extra["sha256"]=re.search(r'EXPECTED="([0-9a-f]{64})"',source[path].decode())[1]
        if item["name"]=="FFTW":
            extra["version"]="3.3.11"
            note+=". Reference measurements only, not a lower bound."
        if item["name"] in ("libxc_helpers","xc_primitives"):
            specs=[s.split() for s in source[path].decode().splitlines() if s.startswith("use "+item["name"]+" ")]
            if len(specs)!=1 or len(specs[0])!=4 or not re.fullmatch("[0-9a-f]{64}",specs[0][-1]):
                raise ValueError("unexpected local lock entry")
            extra.update(version=specs[0][2],sha256=specs[0][3])
        component=add(item["name"],item["location"],note,**extra)
        if item["name"] in ("Libxc","libxc_helpers","xc_primitives"):
            third_party[item["name"]]=component
            if item["name"]!="Libxc":packages[-1]["licenseDeclared"]="MPL-2.0"
        relate(component,item["relation"],top)
    if "libxc_helpers" in third_party:
        relate(third_party["libxc_helpers"],"DEPENDS_ON",third_party["xc_primitives"])
        relate(third_party["libxc_helpers"],"GENERATED_FROM",third_party["Libxc"])
    # Preserve all pinned versions and the exact dependency graph of the
    # optional HTTP reference. No package is downloaded during inventory.
    locked=tomllib.loads(source["benchmarks/service/rust/Cargo.lock"].decode())["package"]
    by_name={}
    by_version={}
    for crate in locked:
        name=crate["name"];v=crate["version"]
        url="https://crates.io/api/v1/crates/"+name+"/"+v+"/download"if "source"in crate else"NOASSERTION"
        purl="pkg:cargo/"+name+"@"+v if "source"in crate else None
        ident=add(name,url,"Optional service benchmark. See benchmarks/service/rust/Cargo.lock.",
                  v,crate.get("checksum"),purl)
        by_name.setdefault(name,[]).append(ident)
        by_version[name,v]=ident
        if "source"not in crate:relate(ident,"TEST_DEPENDENCY_OF",top)
    for crate in locked:
        who=by_version[crate["name"],crate["version"]]
        for dep in crate.get("dependencies",[]):
            tokens=dep.split()
            if len(tokens)>1:other=by_version[tokens[0],tokens[1]]
            elif len(by_name[tokens[0]])==1:other=by_name[tokens[0]][0]
            else:raise ValueError("ambiguous crate version")
            relate(who,"DEPENDS_ON",other)
    for spec in source["research/spectra/requirements.txt"].decode().splitlines():
        if not spec or spec.startswith("#"):continue
        name,version=spec.strip().split("==")
        component=add(name,"https://pypi.org/project/"+name+"/"+version+"/",
            "Pinned for the isolated spectra example only. See research/spectra/requirements.txt.",version,
            purl="pkg:pypi/"+name.lower()+"@"+version)
        relate(component,"TEST_DEPENDENCY_OF",top)
    created=datetime.fromtimestamp(epoch,timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    document=dict(spdxVersion="SPDX-2.3",SPDXID=root,name=label,dataLicense="CC0-1.0",
        documentNamespace="urn:uuid:"+str(uuid.uuid5(uuid.NAMESPACE_URL,"fpp-preview:"+sha+":"+created)),
        creationInfo=dict(creators=["Tool: fpp-source-inventory-1.0"],created=created),
        packages=packages,files=files,relationships=links,
        comment="Source file inventory and selected direct tools. Third-party runtimes and Python transitive environments are external.")
    return document


def encode(document):
    return (json.dumps(document,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--epoch",type=int,default=int(os.environ.get("SOURCE_DATE_EPOCH",datetime.now().timestamp())))
    args=parser.parse_args()
    doc=inventory(args.archive,args.epoch)
    with args.output.open("xb")as output:output.write(encode(doc))
    print(len(doc["files"]),"files",len(doc["packages"]),"packages",len(doc["relationships"]),"relationships")
