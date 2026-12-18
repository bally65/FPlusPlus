#!/bin/zsh
set -eu
D=${1:A}; input=${2:A}; reps=${3:-42}
cd ${0:A:h:h:h}
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
flags=(-O3 -mcpu=native -ffp-contract=off -fno-fast-math)
clang++ $flags -std=c++17 -DACCELERATE_NEW_LAPACK -c bench/v11/dense.cpp -o "$D/compare.o"
gfortran $flags -J"$D" -fopenmp bench/v11/dense.f90 "$D"/{compare,cpu,full,engine,devices,objc_rt}.o \
 -framework Foundation -framework Metal -framework Accelerate -Wl,-needed_framework,CoreML -o "$D/measure"
OMP_WAIT_POLICY=PASSIVE "$D/measure" "$D" "$input" "$reps"
