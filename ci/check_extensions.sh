#!/bin/sh
# Compile-only checks of CUDA code and a native rounding test. No GPU or network needed.
set -eu
cd "$(dirname "$0")/.."
fc=${FC:-gfortran}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export FPLUS_BUILD_DIR="$tmp/cache"
fcompile() {
    "$fc" -std=f2018 -O3 -ffp-contract=off -fno-fast-math -I "$tmp" -J "$tmp" "$@"
}
fcompile -c examples/cuda/driver.f90 -o "$tmp/driver.o"
fcompile -c examples/cuda/vision/reuse.F90 -o "$tmp/reuse.o"
fcompile -c compiler/fxx/tests/ptx/host_driver.f90 -o "$tmp/fixture.o"
fcompile -DFPP_CPU_TRACE -c examples/cuda/vision/reuse.F90 -o "$tmp/host.o"
echo 'PASS compiled both CUDA request paths without a GPU'
fcompile -fPIC -c benchmarks/rounding/wide.f90 -o "$tmp/wide.o"
fcompile -fcheck=all "$tmp/wide.o" benchmarks/rounding/check_guard.f90 -o "$tmp/controls"
"$tmp/controls"
printf '1 0\n2 1\n3 10\n4 0\n5 0\n6 0\n7 1\n8 1\n9 100000000\n' > "$tmp/in"
./fpp run benchmarks/rounding/evaluate.fplus --cpu --link "$tmp/wide.o" -- "$tmp/in" > "$tmp/read"
python3 - "$tmp/read" <<'PY'
import struct
import sys
from pathlib import Path

raw=Path(sys.argv[1]).read_text().split()
if len(raw)!=9*6:
    raise ValueError("expected nine records")
for i,expected in enumerate([1,0,1,0,0,0,0,0,1.5707963705062866]):
    record=[float(x)for x in raw[i*6:(i+1)*6]]
    if any(struct.pack("f",x)!=struct.pack("f",expected)for x in record[3:5]):
        raise ValueError((i,record))
print("PASS F++ and GNU Fortran rounding smoke, all nine operations")
PY
