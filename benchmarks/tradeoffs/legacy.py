"""Run unchanged programs from the 1.3 release in both compilers."""
import argparse
import csv
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ["compiler/fxx/samples/"+s+".fplus" for s in
           ("hello", "loop", "matrix", "network", "quick", "tensor", "full/data", "full/control", "full/scan")]
SOURCES += ["examples/"+s+".fplus" for s in ("spacing", "zeeman", "regression/main", "regression/test_fit")]
SOURCES += ["compiler/fxx/tests/v13/"+s+".fplus" for s in ("math/numerics","math/module","language/control")]


def sha(text):
    return sha256(text).hexdigest()


def execute(cmd, folder, env):
    result = sp.run(cmd, cwd=folder, env=env, stdin=sp.DEVNULL, capture_output=True, timeout=240)
    if result.returncode:
        raise RuntimeError((cmd, result.stderr[-1200:]))
    return result.stdout


def compare(previous, output, private):
    result = []
    for key in SOURCES:
        source = previous / key
        text = source.read_bytes()
        before = sha(text)
        canonical = None
        for label, compiler in [("1.3", previous), ("unchanged", ROOT), ("preserve", ROOT)]:
            cache = private / ("v13" if label == "1.3" else "v14")
            settings = {**os.environ, "FPLUS_BUILD_DIR": str(cache)}
            for name in ("FPLUS_MODULE_DIR","FPLUS_PACKAGE_DIR","FPLUS_LSP_OVERLAY","FPP_MAX_STEPS","FPP_DENY_UNSAFE"):
                settings.pop(name,None)
            wd = private / str(len(result))
            wd.mkdir()
            for name in ("points.csv", "data.csv","fit.fplus"):
                if source.with_name(name).is_file():
                    shutil.copy2(source.with_name(name), wd / name)
            path = wd / source.name
            if label == "preserve":
                execute([ROOT / "fpp", "migrate", source, "-o", path, "--preserve-1.3"], wd, settings)
            else:
                path.write_bytes(text)
            target = wd / "test"
            execute([compiler / "fpp", "build", path, "--cpu", "-o", target], wd, settings)
            results = []
            for trial in range(1, 11):
                answer = wd / f"answer{trial}.csv"
                args = []
                if key.endswith("/full/data.fplus"):
                    args = ["data.csv", answer]
                if key.endswith("regression/main.fplus"):
                    args = [str(trial-0.5), answer]
                if key.endswith(("control.fplus","scan.fplus","zeeman.fplus")):
                    args = [str(trial-6)]
                stdout = execute([target, *args], wd, settings)
                data = answer.read_bytes() if answer.exists() else b""
                if len(args)>1 and not data:
                    raise ValueError("missing CSV")
                results.append((stdout,data))
            if source.read_bytes()!=text:
                raise ValueError("original source changed")
            if label=="1.3":
                canonical=results
            exact = sum(a == b for a,b in zip(canonical, results, strict=True))
            tokens = sum(a.split()==c.split() and b==d for (a,b),(c,d) in zip(canonical, results, strict=True))
            result.append(dict(source=key,mode=label,trials=len(results),exact_stdout_and_csv=exact,
                               tokens_and_exact_csv=tokens,source_sha256=before,edited=int(sha(path.read_bytes()) != before),
                               executable_bytes=target.stat().st_size,
                               output_sha256=sha(b"\0".join(t for row in results for t in row))))
            print(label,key,exact,tokens,flush=True)
    with output.open("x", newline="") as f:
        writer=csv.DictWriter(f, fieldnames=list(result[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(result)
    if not all(row["trials"]==row["tokens_and_exact_csv"] for row in result):
        raise ValueError("output mismatch")
    print("PASS",len(SOURCES),"programs in three configurations, ten runs per configuration")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("v13",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="Fpp old programs ") as directory:
        compare(args.v13.resolve(), args.output.resolve(), Path(directory))
