"""Verify local reference data. Network access requires --fetch."""

import argparse
import csv
import hashlib
import subprocess
from pathlib import Path

args = argparse.ArgumentParser(description=__doc__)
args.add_argument(
    "--fetch", action="store_true", help="download missing tables over HTTPS"
)
root = Path(__file__).resolve().parent
download = args.parse_args().fetch
(root / "data").mkdir(exist_ok=True)

with (root / "sources.csv").open() as pins:
    for row in csv.DictReader(pins):
        path = root / row["file"]
        if path.is_file():
            data = path.read_bytes()
        elif download:
            data = subprocess.check_output(
                [
                    "curl",
                    "--proto",
                    "=https",
                    "-fsSL",
                    "--retry",
                    "3",
                    "--max-time",
                    "90",
                    row["url"],
                ]
            )
        else:
            raise SystemExit(
                f"Missing {path.name}. Run ./run.sh --fetch to get the pinned tables."
            )
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise SystemExit(
                f"SHA-256 mismatch for {path.name}. Check upstream revisions in sources.csv."
            )
        if not path.exists():
            with path.open("xb") as output:
                output.write(data)
        print(f"Verified {path.name}", flush=True)
