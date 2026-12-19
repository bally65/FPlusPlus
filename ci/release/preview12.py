"""Compare every public preview 12 download against the release, its tree and its receipt."""

import argparse
import hashlib
import json
import subprocess as sp
import sys
from pathlib import Path
from zipfile import ZipFile

REVISION = "326962b32749bbc56e4c2d032d5de0240fd8590a"
TAG = "v1.4.0-preview.12"
PREFIX = "FPlusPlus-1.4.0-preview12"
KEY = "3b27edda1e0ef573ff649cf7a6414c8b83512b5a79a58d20ab4a1a41a83d01f7"
EXPECTED = Path(__file__).with_suffix(".sha256")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_downloads(folder):
    raw = EXPECTED.read_bytes()
    items = {n: d for d, n in (s.split("  ") for s in raw.decode().splitlines())}
    require(
        len(items) == 10 and set(items) == {p.name for p in folder.iterdir()},
        "asset names",
    )
    for name, value in items.items():
        file = folder / name
        require(
            file.is_file()
            and not file.is_symlink()
            and digest(file.read_bytes()) == value,
            name,
        )
    require(
        (folder / "SHA256SUMS").read_bytes() == raw[: raw.rindex(b"\n", 0, -1) + 1],
        "release list",
    )
    return items


def archive_names(archive, prefix):
    names = archive.namelist()
    require(
        all(n.startswith(prefix) for n in names) and len(names) == len(set(names)),
        "archive names",
    )
    return {n[len(prefix) :] for n in names}


def check_sources(folder, tree, items):
    def git(*args):
        return sp.check_output(["git", *args], cwd=tree)

    require(git("rev-parse", "HEAD").decode().strip() == REVISION, "release commit")
    require(
        not git("status", "--porcelain", "--untracked-files=all"),
        "expected clean checkout",
    )
    index = {}
    for row in git("ls-tree", "-r", "-z", "HEAD").decode().strip("\x00").split("\x00"):
        info, name = row.split("\t")
        mode, kind, _ = info.split()
        require(kind == "blob" and mode in ("100644", "100755"), name)
        index[name] = int(mode, 8)
    root = PREFIX + "/"
    outer = PREFIX + "-bundle/"
    with (
        ZipFile(folder / (PREFIX + ".zip")) as source,
        ZipFile(folder / (PREFIX + "-bundle.zip")) as bundle,
    ):
        names = archive_names(source, root)
        require(names == set(index), "tag and source archive entries")
        contents = archive_names(bundle, outer)
        sums = bundle.read(outer + "CONTENTS.sha256").decode().splitlines()
        catalog = {n: d for d, n in (s.split("  ") for s in sums)}
        require(
            len(sums) == len(catalog)
            and set(catalog) == contents - {"CONTENTS.sha256"},
            "bundle contents",
        )
        expected = {"CONTENTS.sha256", "START-HERE.md"}
        for name, mode in index.items():
            path = root + name
            expected.add(path)
            data = (tree / name).read_bytes()
            require(source.read(path) == data == bundle.read(outer + path), path)
            require(digest(data) == catalog[path], path)
            for z, p in ((source, path), (bundle, outer + path)):
                # The small ZIP preserves a more restrictive local mode on
                # one non-executable report. Git tracks the executable bit.
                expected_mode = mode
                if (
                    z is source
                    and name == "compiler/fxx/results/system/postgres-service.csv"
                ):
                    expected_mode = 0o100600
                    require(mode == 0o100644, "unexpected executable bit")
                require(z.getinfo(p).external_attr >> 16 == expected_mode, "mode " + p)
        for name, value in items.items():
            if name in ("SHA256SUMS", PREFIX + "-bundle.zip"):
                continue
            path = "archives/" + name
            expected.update([path, path + ".sha256"])
            require(digest(bundle.read(outer + path)) == value == catalog[path], path)
            sidecar = bundle.read(outer + path + ".sha256")
            require(
                sidecar == f"{value}  {name}\n".encode()
                and digest(sidecar) == catalog[path + ".sha256"],
                path,
            )
        require(
            contents == expected
            and digest(bundle.read(outer + "START-HERE.md"))
            == catalog["START-HERE.md"],
            "unexpected bundle entry",
        )
    return len(index)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path)
    parser.add_argument("tagged_tree", type=Path)
    parser.add_argument("output", type=Path, help="new directory")
    args = parser.parse_args()
    folder, tree = args.downloads.resolve(), args.tagged_tree.resolve()
    items = check_downloads(folder)
    count = check_sources(folder, tree, items)
    print(
        f"PASS all ten GitHub assets and {count} tagged files with matching executable bits",
        flush=True,
    )
    evidence = folder / (PREFIX + "-evidence.zip")
    sp.run(
        [
            sys.executable,
            "-B",
            "tools/release/bundle.py",
            evidence,
            "--fingerprint",
            KEY,
        ],
        cwd=tree,
        check=True,
    )
    sp.run([sys.executable, "-B", "tools/report/verify.py"], cwd=tree, check=True)
    with ZipFile(evidence) as receipt:
        sbom = receipt.read("source.spdx.json")
    args.output.mkdir()
    (args.output / "source.spdx.json").write_bytes(sbom)
    predicate = {
        "release": f"https://github.com/bally65/FPlusPlus/releases/tag/{TAG}",
        "commit": REVISION,
        "scope": "Release asset verification after publication. The workflow did not produce the original binaries or run the Apple hardware experiments.",
        "sourceZipModeNote": "compiler/fxx/results/system/postgres-service.csv is 0600 in the smaller source ZIP and 0644 in Git and the bundle.",
        "assets": len(items),
        "sourceFiles": count,
        "previewKeySha256": KEY,
        "spdxSha256": digest(sbom),
        "checks": [
            "release-sha256",
            "git-tree-and-executable-bits",
            "bundle-contents",
            "preview-signature",
            "SPDX-2.3-inventory",
            "offline-results",
        ],
    }
    (args.output / "verification.json").write_text(
        json.dumps(predicate, separators=(",", ":")) + "\n"
    )
    print("PASS release verification report and SPDX export")


if __name__ == "__main__":
    main()
