"""Replay a pinned JSONTestSuite input corpus with the actual F++ JSON parser."""

import argparse
import collections
import csv
import hashlib
import json
import os
import re
import subprocess as sp
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REV = "1ef36fa01286573e846ac449e8683f8833c5b26a"
INVALID = r"F\+\+ (invalid UTF-8 (?:leading byte|continuation)|truncated UTF-8|invalid Unicode scalar) at line [0-9]+"


def git(root, *args):
    return sp.check_output(["git", "-C", root, *args], text=True).strip()


def probe(exe, path, folder):
    try:
        p = sp.run([exe, path], cwd=folder, capture_output=True, timeout=5, check=False)
    except sp.TimeoutExpired:
        return "timeout", "5s"
    out = p.stdout.decode("utf8", "replace").strip()
    error = p.stderr.decode("utf8", "replace")
    if p.returncode == 0:
        if out == "ACCEPT_REPARSED":
            return "accept", "encoded_and_reparsed"
        if out.startswith("ACCEPT_"):
            return "accept", out
        if out.startswith("REJECT "):
            return "reject", " ".join(out.split())[:130]
    if p.returncode > 0:
        match = re.search(INVALID, error)
        if match:
            return "reject_utf8", match[1]
    return "error", str(p.returncode)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("corpus", type=Path)
    ap.add_argument("out", type=Path, help="new directory")
    ap.add_argument(
        "--syntax", action="store_true", help="test the separate grammar checker"
    )
    ap.add_argument("--strict-object", action="store_true",
                    help="verify the separate, duplicate-rejecting mapping contract")
    args = ap.parse_args()
    if args.syntax and args.strict_object:
        ap.error("choose one parser profile")
    entry = "check_syntax.fplus" if args.syntax else "json_probe.fplus"
    repo = HERE.parents[2]
    corpus = args.corpus.resolve()
    if git(corpus, "rev-parse", "HEAD") != REV or git(
        corpus, "status", "--porcelain", "--", "test_parsing"
    ):
        raise ValueError("use a clean JSONTestSuite checkout at " + REV)
    args.out.mkdir()
    paths = sorted((corpus / "test_parsing").glob("*.json"))
    if len(paths) != 318:
        raise ValueError("wrong test count")
    results = []
    stats = {}
    with tempfile.TemporaryDirectory(prefix="json-fpp-") as work:
        d = Path(work).resolve()
        env = {**os.environ, "FPLUS_BUILD_DIR": str(d / "cache")}
        for backend, opt in (("GNU", "--cpu"), ("LLVM", "--llvm")):
            exe = d / backend
            sp.run(
                [
                    repo / "fpp",
                    "build",
                    HERE / entry,
                    opt,
                    "--deny-unsafe",
                    "-o",
                    exe,
                ],
                cwd=d,
                env=env,
                check=True,
                timeout=360,
            )
            counts = collections.Counter()
            for path in paths:
                if path.is_symlink():
                    raise ValueError(path.name)
                kind = path.stem[0]
                expected = {"y": "accept", "n": "reject", "i": "policy"}[kind]
                observed, detail = probe(exe, path, d)
                simple = "reject" if observed == "reject_utf8" else observed
                verdict = "unclassified"
                if simple in ("accept", "reject"):
                    verdict = (
                        "policy"
                        if kind == "i"
                        else "pass"
                        if expected == simple
                        else "fail"
                    )
                counts[kind + "_" + verdict] += 1
                results.append(
                    {
                        "backend": backend,
                        "case": path.name,
                        "digest": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "expected": expected,
                        "observed": observed,
                        "status": verdict,
                        "note": detail,
                    }
                )
            stats[backend] = dict(counts)
            print(backend, stats[backend], flush=True)
    with (args.out / "cases.tsv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(results[0]), delimiter="\t", lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(results)
    summary = {
        "source_sha256": hashlib.sha256((HERE / entry).read_bytes()).hexdigest(),
        "profile": entry,
        "syntax_sha256": hashlib.sha256(
            (repo / "compiler/fxx/stdlib/json_syntax.fplus").read_bytes()
        ).hexdigest()
        if args.syntax
        else None,
        "git_commit": git(repo, "rev-parse", "HEAD"),
        "corpus": REV,
        "sha256": hashlib.sha256((args.out / "cases.tsv").read_bytes()).hexdigest(),
        "counts": stats,
        "skipped": 0,
        "rejected_before_parse": sum(x["observed"] == "reject_utf8" for x in results),
        "accept_reparse_problem": None
        if args.syntax
        else sum(
            x["observed"] == "accept" and x["note"] != "encoded_and_reparsed"
            for x in results
        ),
    }
    # Never recode a deviation from the syntax corpus as a syntax pass.
    differences = [r for r in results if r["status"] in ("fail", "unclassified")]
    known = {"y_object_duplicated_key.json", "y_object_duplicated_key_and_value.json"}
    strict = (
        not args.syntax and len(differences)==4
        and {(r["backend"],r["case"]) for r in differences} ==
            {(k,f) for k in ("GNU","LLVM") for f in known}
        and all(r["observed"]=="reject" and r["note"].endswith("duplicate object key") for r in differences)
        and summary["accept_reparse_problem"]==0
    )
    summary["strict_object_contract"] = None if args.syntax else strict
    summary["syntax_corpus_deviations"] = [[r["backend"],r["case"]] for r in differences]
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    if (args.strict_object and not strict) or (not args.strict_object and differences):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
