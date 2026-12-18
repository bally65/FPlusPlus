#!/bin/zsh
set -eu
bundles=${1:A}; results=${2:A}
mkdir -p "$results"
cd ${0:A:h:h:h}
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
flags=(-O3 -mcpu=native -fno-fast-math -ffp-contract=off)
if (( $# == 2 ));then set -- "$@" dense1024 square512 rect768 grid;fi
for key in ${@:3};do
  D="$bundles/$key"
  (cd "$D"; shasum -a 256 -c model.sha256 >/dev/null)
  read -r m k n rest < "$D/device.shape"
  clang++ -std=c++17 $flags -DROWS=$m -DKIN=$k -DNOUT=$n -DACCELERATE_NEW_LAPACK -c bench/v12/compare.cpp -o "$D/compare.o"
  gfortran $flags -J"$D" -fopenmp bench/v12/measure.f90 "$D"/{compare,part,all,engine,devices,objc_rt}.o \
   -framework Foundation -framework Metal -framework Accelerate -Wl,-needed_framework,CoreML -o "$D/measure"
  for i in 1 2 3;do
    grid=0
    [[ $key == grid ]] && grid=1
    prefix="$results/$key-$i"
    OMP_WAIT_POLICY=PASSIVE "$D/measure" "$D" "$prefix" "$i" "$grid" 2>"$prefix.log" || { cat "$prefix.log";exit 1; }
    echo "$key $i"; tail -3 "$prefix.log"
  done
done
