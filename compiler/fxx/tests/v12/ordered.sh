#!/bin/zsh
set -eu
cd ${0:A:h:h:h}
d=build/v12/ordered
mkdir -p $d
for bytes in 4 8;do
  ty=input
  [[ $bytes == 8 ]] && ty=input64
  for n in 1 2 3 4 5 17 65539;do
    for op in 'dot(x,y)' 'sum(x*y)' 'mean(x*y)';do
      avg=.false.
      [[ $op == mean* ]] && avg=.true.
      print "integer,parameter::rk=$bytes,n=$n\nlogical,parameter::avg=$avg" >$d/case.inc
      print "x = $ty($n)\ny = $ty($n)\nexport($op)" >$d/test.fplus
      ./fpp object $d/test.fplus --direct -o $d/test.o
      gfortran -I$d -O2 -fno-fast-math -ffp-contract=off tests/v12/reduce.f90 $d/test.o -o $d/check
      $d/check
    done
  done
  otool -tvV $d/test.o >$d/$bytes.s
  if [[ $bytes == 4 ]];then grep -m1 'fmul.4s' $d/$bytes.s;else grep -m1 'fmul.2d' $d/$bytes.s;fi
done
