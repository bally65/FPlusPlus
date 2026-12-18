#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p build
FC=${FC:-gfortran}
CXX=${CXX:-g++-16}
"$FC" --version | head -1
"$CXX" --version | head -1
./fxx bench/rows.fxx >build/rows.f90
flags="-O3 -ffp-contract=off -fno-fast-math"
for impl in hand fxx; do
    src=bench/hand.f90
    if [ "$impl" = fxx ]; then src=build/rows.f90; fi
    "$FC" $flags -S "$src" -o build/"$impl".s
    sed -E -e '/^[[:space:]]*\.file/d' -e "s/${impl}(32|64)/kernel\\1/g" build/"$impl".s >build/"$impl".normalized
    "$FC" $flags -c "$src" -o build/"$impl".o
done
if cmp -s build/hand.normalized build/fxx.normalized; then echo 'Normalized assembly identical'; else echo 'Assembly differs, inspect build/*.normalized'; fi
"$CXX" -std=c++17 $flags bench/rows.cpp bench/timing.cpp build/hand.o build/fxx.o -o build/timing
build/timing >build/timing.csv
