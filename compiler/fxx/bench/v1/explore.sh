#!/bin/zsh
set -eu
cd ${0:A:h:h:h}
D=build/v1/explore
mkdir -p $D
gfortran bench/v1/sweep.f90 -o $D/sweep
$D/sweep >$D/tiles.f90
for fc in gfortran flang; do
  $fc -O3 -mcpu=native -ffp-contract=off -fno-fast-math -c $D/tiles.f90 -o $D/$fc.o
  gfortran -O3 -ffp-contract=off -Wl,-export_dynamic bench/v1/explore.f90 $D/$fc.o -o $D/test
  $D/test > "$D/$fc.txt"
  print "$D/$fc.txt"
done
