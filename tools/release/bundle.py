"""Verify an entire local preview set. Inputs are read without extracting files."""
from pathlib import Path
import argparse
import csv
import gzip
import io
import math
import struct
import json
from attest import verify, unpack
from inventory import checksum, load_archive
from validate import inspect


def need(value, problem):
    if not value:
        raise ValueError(problem)


def compare(source, standalone, original, registry, doc):
    check = set(standalone)-{"LICENSE","MANIFEST.sha256"}
    expected = {"seed.fplus","scanner.fplus","stage0.f90","runtime.f90","summary.fplus",
                "migrate.fplus","self.sh","KIT.md"}
    need(check == expected, "unexpected independent compiler contents")
    for filename in expected:
        need(standalone[filename] == source["compiler/fxx/tools/bootstrap/"+filename], filename)
    need(source["LICENSE"] == standalone["LICENSE"],"standalone license")
    for name in ("COPYING","NOTICE","AUTHORS","CITATION.cff","functions.tsv","provenance.tsv","project.json","fields.json",
                 "demo/test101.csv","demo/expected.txt"):
        need(original[name] == registry[name], name)
    need(registry["app/main.fplus"] == original["fpp/main.fplus"],"project entry")
    for name in ("COPYING","NOTICE"):
        need(registry["app/"+name] == original[name], name)
    need(registry["run.sh"] == source["examples/libxc_package/run.sh"],"registry driver")
    need(registry["README.md"] == source["examples/libxc_package/REGISTRY.md"],"registry guide")
    need(registry["source/fpp.pkg"] == source["examples/libxc_package/helpers.pkg"],"declarations")
    need(registry["app/fpp.lock"] == source["examples/libxc_package/registry.lock"],"project lock")
    for module in ["primitives",*(f"unit{i:03}" for i in range(111))]:
        path=module+".fplus"
        need(registry["source/"+path] == original["fpp/"+path],path)
    lines=registry["app/fpp.lock"].decode().splitlines()
    need(len(lines)==4 and lines[0]=="FPP-LOCK 1","lock header")
    need(lines[1]=="manifest "+checksum(registry["app/fpp.pkg"]),"manifest checksum")
    objects={entry["name"]:entry for entry in doc["packages"]}
    mapped=set()
    for item in lines[2:]:
        role,name,version,digest=item.split()
        need(role=="use" and name in ("libxc_helpers","xc_primitives"),"lock entry")
        internal="registry/"+name+"-"+version+".fpk"
        need(checksum(registry[internal])==digest,internal)
        mapped.add(internal)
        row=objects[name]
        need(row["versionInfo"]==version and row["licenseDeclared"]=="MPL-2.0","package metadata")
        need(row["checksums"]==[{"algorithm":"SHA256","checksumValue":digest}],"SPDX lock checksum")
        if name=="xc_primitives":
            need(original["demo/store/"+digest+".fpk"]==registry[internal],"primitive packet")
    need(len(mapped)==2 and {k for k in registry if k.endswith(".fpk")}==mapped,"registry membership")
    print("PASS standalone compiler sources, 112 module files, two locked packets, licenses and reference data")


def service_times(source, archive):
    # The five historical timing batches shipped under their original SHA256SUMS layout.
    root, data=load_archive(archive, index="SHA256SUMS")
    need(root=="service-times","service archive prefix")
    groups=("baseline","queue","queue-repeat","release-a","release-b")
    expected={g+"/"+name for g in groups for name in ("runs.csv","summary.csv","latencies.i64le.gz")}
    need(set(data)==expected|{"README.md","SHA256SUMS","check.py"},"unexpected timing files")
    need(data["check.py"].rstrip(b"\n")==source["benchmarks/service/check.py"].rstrip(b"\n"),"historical checker")
    total=0
    for group in groups:
        for name in ("runs.csv","summary.csv"):
            path=group+"/"+name
            need(source["benchmarks/results/service/"+path]==data[path],"service result drift")
        rows=list(csv.DictReader(io.StringIO(data[group+"/runs.csv"].decode("utf-8"))))
        need(len(rows)==300,"service trials")
        with gzip.GzipFile(fileobj=io.BytesIO(data[group+"/latencies.i64le.gz"]),mode="rb") as samples:
            for row in rows:
                n=int(row["Requests"])
                need(n==8192 and int(row["Failures"])==0, "unexpected request or failure count")
                raw=samples.read(n*8)
                need(len(raw)==n*8,"missing service timings")
                times=sorted(struct.unpack("<8192q",raw))
                need(times[0]>0,"invalid timing")
                for column,rank in (("P50",500),("P99",990),("P999",999),("Worst",1000)):
                    us=times[(n*rank+999)//1000-1]/1000
                    need(math.isclose(us,float(row[column]),abs_tol=1e-6,rel_tol=0), (group,column))
                total+=n
            need(not samples.read(1),"extra timing samples")
    print("PASS",total,"service latencies, four quantiles each for 1,500 processes")


def compare_cuda(source, kit):
    prefix="examples/cuda/"
    shared={"LICENSE":"LICENSE","THIRD_PARTY_NOTICES.md":"THIRD_PARTY_NOTICES.md",
            "run.py":prefix+"vision/portable.py","README.md":prefix+"vision/KIT.md",
            "driver.f90":prefix+"driver.f90"}
    for file in ("network.inc","device_info.f90","compare.F90","layer1.fplus","layer2.fplus","layer3.fplus"):
        shared["vision/"+file]=prefix+"vision/"+file
    for name,path in shared.items():
        need(kit[name]==source[path],name)
    records=source["compiler/fxx/results/ai/ptx/vision/modules.sha256"].decode()
    indexed={file:sha for sha,file in (row.split()for row in records.splitlines())}
    expected=set(shared)|{"MANIFEST.sha256"}
    for sm in (70,75,80,86,89,90,100,120):
        for i in (1,2,3):
            file=f"ptx/sm_{sm}/layer{i}.ptx"
            need(checksum(kit[file])==indexed[f"{sm}_layer{i}.ptx"],file)
            expected.add(file)
    need(set(kit)==expected,"unexpected CUDA kit contents")
    print("PASS CUDA validation kit, 24 PTX sources and standalone Fortran driver files")


def validate(evidence,fingerprint,schema=None):
    doc=verify(evidence,fingerprint)
    receipt=json.loads(unpack(evidence)["snapshot.json"])
    need(len(receipt["subjects"])==7 and
         {r["role"] for r in receipt["subjects"]}=={"source","patch","companion"},"unexpected release roles")
    directory=evidence.parent
    archive=next(directory/s["name"]for s in receipt["subjects"]if s["role"]=="source")
    patch=next(directory/s["name"]for s in receipt["subjects"]if s["role"]=="patch")
    need(patch.name==archive.stem+".patch" and archive.suffix==".zip","source and patch names")
    inspect(doc,archive,schema)
    companions=[directory/s["name"]for s in receipt["subjects"]if s["role"]=="companion"]
    timing=directory/"FPlusPlus-M5-service-times.zip"
    need(companions.count(timing)==1 and len(companions)==5,"expected five signed companion archives")
    components={}
    for file in companions:
        if file==timing:continue
        key,stored=load_archive(file)
        need(file.name==key+".zip" and key not in components,"companion label")
        components[key]=stored
    labels=("FPlusPlus-Self-1.4.0","FPlusPlus-Libxc-7.2.1","FPlusPlus-Libxc-Registry-7.2.1")
    cuda="FPlusPlus-CUDA-1.4.0"
    need(set(components)==set(labels)|{cuda},"unexpected companion archives")
    source=load_archive(archive)[1]
    compare(source,*(components[k] for k in labels),doc)
    compare_cuda(source,components[cuda])
    logs=source["compiler/fxx/results/ai/ptx/vision/kit/m5.log"].decode().splitlines()
    records=[x["sha256"] for x in receipt["subjects"] if x["name"]==cuda+".zip"]
    need(len(records)==1 and [x.split()[-1]for x in logs if x.startswith("PASS 24 matching PTX files")]
         ==records*2,"reproducible CUDA tool archive")
    service_times(source,timing)
    print("PASS digests of all artifacts in one preview receipt")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence",type=Path)
    parser.add_argument("--fingerprint",required=True)
    parser.add_argument("--schema",type=Path)
    args=parser.parse_args()
    validate(args.evidence,args.fingerprint,args.schema)
