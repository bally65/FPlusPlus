"""Assemble the standalone CUDA test from the 24 recorded PTX sources."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from portable import TARGETS, files, sha, need

VISION = Path(__file__).resolve().parent
ROOT = VISION.parents[2]
LABEL = "FPlusPlus-CUDA-1.4.0"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modules", type=Path, help="output of tests/ptx/vision.py --ptx")
    parser.add_argument("out", type=Path, help="new output directory")
    args = parser.parse_args()
    records = ROOT / "compiler/fxx/results/ai/ptx/vision/modules.sha256"
    digests = {name: value for value, name in (line.split() for line in records.read_text().splitlines())}
    items = {"README.md": VISION / "KIT.md", "run.py": VISION / "portable.py",
             "LICENSE": ROOT / "LICENSE", "THIRD_PARTY_NOTICES.md": ROOT / "THIRD_PARTY_NOTICES.md",
             "driver.f90": VISION.parent / "driver.f90"}
    for name in ("network.inc", "compare.F90", "device_info.f90", "layer1.fplus", "layer2.fplus", "layer3.fplus"):
        items["vision/" + name] = VISION / name
    for arch in TARGETS:
        for index in (1, 2, 3):
            source = args.modules / f"{arch}_layer{index}.ptx"
            need(sha(source.read_bytes()) == digests[source.name], source.name)
            items[f"ptx/sm_{arch}/layer{index}.ptx"] = source
    need(set(items) == files(), "unexpected files")
    data = {name: source.read_bytes() for name, source in items.items()}
    for name in items:
        if name.startswith("ptx/"):
            p = Path(name)
            original = p.parent.name[3:] + "_" + p.name
            need(sha(data[name]) == digests[original], original)
    data["MANIFEST.sha256"] = "".join(f"{sha(data[name])}  {name}\n" for name in sorted(data)).encode()
    args.out.mkdir()
    dest = args.out / (LABEL + ".zip")
    with ZipFile(dest, "x") as z:
        for name, body in sorted(data.items()):
            entry = ZipInfo(LABEL + "/" + name, (2026, 12, 19, 0, 0, 0))
            entry.compress_type = ZIP_DEFLATED
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, body)
    digest = sha(dest.read_bytes())
    (args.out / (dest.name + ".sha256")).write_text(digest + "  " + dest.name + "\n")
    print("PASS 24 matching PTX files,", len(data), "files in kit,", digest)


if __name__ == "__main__":
    main()
