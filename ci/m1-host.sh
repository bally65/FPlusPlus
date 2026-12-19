#!/bin/sh
# Native Unix M1 smoke. No external fixtures, account credentials or package downloads.
set -eu
cd "$(dirname "$0")/.."
root=$PWD
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
export FPLUS_BUILD_DIR="$d/build" PYTHONDONTWRITEBYTECODE=1
export FPP_FRONT_CHECKS=1
echo "M1_CPU $(uname -sm)"
prefix=conformance/m1
./fpp run "$prefix/numeric/smoke.fplus" --std=m1 --cpu --deny-unsafe
./fpp run "$prefix/arrays/array_ok.fplus" --std=m1 --cpu --deny-unsafe -- 7
./fpp run "$prefix/matmul/packed.fplus" --cpu --deny-unsafe
./fpp run "$prefix/arrays/layout_contract.fplus" --std=m1 --cpu --deny-unsafe
"$prefix/native/verify.sh" cpu
python3 -B "$prefix/language/unit_range.py" cpu
python3 -B "$prefix/arrays/index_proof.py" --modes cpu
python3 -B "$prefix/borrow/verify.py" --modes cpu
python3 -B "$prefix/language/verify_cleanup.py" --rounds 32
python3 -B "$prefix/system/check.py" --rounds 2000
python3 -B "$prefix/feedback/verify.py" --modes cpu
./fpp run examples/science/hydrogen_pair.fplus --std=m1 --deny-unsafe --cpu -- 100
python3 -B "$prefix/feedback/frontend.py" --controls
python3 -B "$prefix/language/integer_edges.py" --modes cpu
python3 -B "$prefix/matmul/differential.py" --modes cpu
echo "PASS M1 native semantics, memory and integer matrix"
"${CC:-cc}" -std=c11 -Wall -Werror -O2 -c "$prefix/system/abi.c" -o "$d/abi.o"
./fpp run "$prefix/system/abi.fplus" --cpu --link "$d/abi.o"
cp -R examples/local_packages/app "$d/demo"
./fpp pack examples/local_packages/units --registry "$d/catalog"
./fpp pack examples/local_packages/geometry --registry "$d/catalog"
./fpp vendor "$d/demo" --registry "$d/catalog"
mv "$d/catalog" "$d/offline"
./fpp verify "$d/demo"
./fpp build "$d/demo/main.fplus" --locked --offline --std=m1 --incremental --cache -o "$d/demo.exe"
"$d/demo.exe"
echo "PASS M1 package lock and offline compilation"
./fpp run compiler/fxx/tests/system/db_cases.fplus --cpu --services
echo "PASS M1 host service profile SQLite"
./fpp run "$prefix/library/openssl_checks.fplus" --cpu --services
python3 -B "$prefix/language/grammar.py"
python3 -B "$prefix/feedback/diagnostics.py" cpu
python3 -B "$prefix/matmul/session.py"
