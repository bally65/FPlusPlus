#!/bin/zsh
set -eu
set -o pipefail
cd ${0:A:h:h:h}
D=build/v11/checks
mkdir -p $D
for bytes in 4 8;do
  f=samples/map.fplus
  [[ $bytes == 8 ]] && f=samples/map64.fplus
  for n in 1 2 3 4 5 17 65539;do
    sed "s/65539/$n/g" $f > $D/a.fplus
    print "integer,parameter::rk=$bytes,n=$n" > $D/size.inc
    ./fpp object $D/a.fplus -o $D/a.o
    gfortran -I$D -ffp-contract=off tests/v11/map.f90 $D/a.o -o $D/a
    $D/a
  done
  otool -tvV $D/a.o >$D/asm$bytes.txt
  if [[ $bytes == 4 ]];then grep -m1 'fmul.4s' $D/asm4.txt;else grep -m1 'fmul.2d' $D/asm8.txt;fi
done
./fpp object bench/v1/gemm32.fplus -o $D/gemm.o
otool -tvV $D/gemm.o >$D/gemm.s
grep -m1 'fmul.4s' $D/gemm.s
./fpp run samples/quick.fplus --llvm > $D/output
awk '{for(i=1;i<=NF;i++)v[++n]=$i} END{exit !(n==6&&v[1]==22&&v[2]==28&&v[3]==49&&v[4]==64&&v[5]==91&&v[6]==25)}' $D/output
echo 'PASS full program via LLVM'
./fpp object bench/v1/dot.fplus --direct -o $D/dot.o
if ./fpp object bench/v1/gemm32.fplus --direct -o $D/not.o 2>$D/log;then exit 1;fi
grep -Eq 'IR needs identical shapes|unsupported operation' $D/log
echo 'PASS direct IR accepts dot and rejects matrix multiplication'
