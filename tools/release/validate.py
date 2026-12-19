"""Verify source file membership, dependency references and SPDX JSON structure."""
import argparse
from collections import Counter
from pathlib import Path
import json

from attest import verify
from inventory import checksum,load_archive,legacy_digest

SCHEMA_DIGEST="239208b7ac287b3cf5d9a9af23f9d69863971102a5e1587a27a398b43490b89b"


def inspect(doc,src,schema=None):
    if schema:
        from jsonschema import Draft7Validator
        raw=schema.read_bytes()
        if checksum(raw)!=SCHEMA_DIGEST:raise ValueError("expected the pinned SPDX v2.3 JSON schema")
        validator=Draft7Validator(json.loads(raw))
        errors=list(validator.iter_errors(doc))
        if errors:raise ValueError([(e.json_path,e.message[:240])for e in errors[:10]])
        print("PASS SPDX 2.3 JSON schema")
    if doc["spdxVersion"]!="SPDX-2.3":raise ValueError("expected SPDX 2.3")
    name,files=load_archive(src)
    packages=doc["packages"]
    entries=doc["files"]
    index={e["fileName"]:e for e in entries}
    if len(index)!=len(entries)or set(index)!={"./"+x for x in files}:
        raise ValueError("SPDX file list differs")
    for path,data in files.items():
        expected={"SHA256":checksum(data),"SHA1":legacy_digest(data)}
        found={part["algorithm"]:part["checksumValue"] for part in index["./"+path]["checksums"]}
        if expected!=found:raise ValueError("file digest mismatch "+path)
    top=packages[0]
    code=legacy_digest("".join(sorted(legacy_digest(v)for v in files.values())).encode())
    if code!=top["packageVerificationCode"]["packageVerificationCodeValue"]:
        raise ValueError("bad package verification code")
    if top["checksums"]!=[{"algorithm":"SHA256","checksumValue":checksum(src.read_bytes())}]:
        raise ValueError("bad package digest")
    ids=[entry["SPDXID"] for entry in [doc,*entries,*packages]]
    known=set(ids)
    if len(ids)!=len(known):raise ValueError("duplicate identifiers")
    pairs=set()
    dates=Counter()
    for edge in doc["relationships"]:
        stat=(edge["spdxElementId"],edge["relationshipType"],edge["relatedSpdxElement"])
        if not {stat[0],stat[2]}<=known or stat in pairs:raise ValueError(("invalid relationship",stat))
        dates[stat[1]]+=1
        pairs.add(stat)
    for row in entries:
        if (top["SPDXID"],"CONTAINS",row["SPDXID"])not in pairs:raise ValueError("unlinked file")
    for item in packages[1:]:
        if not any(item["SPDXID"] in (link[0],link[2])for link in pairs):raise ValueError("unlinked package")
    print("PASS",name,len(files),"source files",len(packages),"packages",len(pairs),"relationships")
    return dict(files=len(files),packages=len(packages),relationships=len(pairs),types=dict(dates))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("archive",type=Path)
    ap.add_argument("evidence",type=Path)
    ap.add_argument("--fingerprint",required=True)
    ap.add_argument("--schema",type=Path)
    options=ap.parse_args()
    statement=verify(options.evidence,options.fingerprint)
    print(inspect(statement,options.archive,options.schema))
