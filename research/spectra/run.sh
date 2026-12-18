#!/bin/zsh -f
# Build and run this experiment with the toolchain in this checkout.
set -euo pipefail
cd "${0:A:h}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
export FPLUS_BUILD_DIR="$PWD/build/compiler"
PYTHON=${PYTHON:-python3}
"$PYTHON" fetch.py "$@"
"$PYTHON" -c 'import numpy, pandas, scipy'
mkdir -p build/results
for name in field phase zeeman gap; do
  ../../fpp object "native/$name.fplus" -o "build/$name.o"
  clang -dynamiclib "build/$name.o" -o "build/$name.dylib"
done
for script in sweep validate physics verify; do
  "$PYTHON" "$script.py"
done
