#!/bin/sh
set -eu
cd "$(dirname "$0")/../../../.."
root=$(pwd)
test -f ./compiler/fxx/src/tree.f90
uname -smr
if [ -f /etc/alpine-release ];then cat /etc/alpine-release;fi
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
gfortran --version|head -1
zsh --version
export GCC_COLORS= TMPDIR="$d"
./fpp --version
export FPLUS_BUILD_DIR="$d/compiled"
mkdir -p "$FPLUS_BUILD_DIR"
cd compiler/fxx
check_stack(){
  readelf -W -l "$1" >"$d"/segments
  grep 'GNU_STACK' "$d"/segments |grep -Eq ' RW +0x'
  if grep -E ' RWE +0x' "$d"/segments;then echo "rwx segment";exit 1;fi
}
echo start-compiler
export FPP_FRONT_CHECKS=1
front=$(./fpp compiler-path)
test -x "$front"
cd ../..
check_stack "$front"
echo end-compiler
for name in numeric fpclass integers recursive control text containers records json_cases dynamic seven generic unsigned callable transforms;do
  echo "test $name"
  ./fpp build compiler/fxx/tests/v14/$name.fplus --debug -o "$d"/demo
  check_stack "$d"/demo
  for i in 1 2 3 4 5 6 7 8 9 10;do
    "$d"/demo >"$d"/check
    if test "$i" = 1;then cp "$d"/check "$d"/first;else cmp "$d"/first "$d"/check;fi
  done
  echo "PASS $name x10"
done
./fpp build compiler/fxx/tests/v14/results.fplus --debug -o "$d"/results
for i in 1 2 3 4 5 6 7 8 9 10; do "$d"/results "$d/result$i" >"$d"/check;done
echo "PASS results x10"
./fpp build examples/science/main.fplus --debug -o "$d"/wave
"$d"/wave
echo "PASS wave"
cd examples/interop
gcc -std=c11 -O2 -c provider.c -o "$d"/fixture.o
../../fpp build use_c.fplus --debug --link "$d"/fixture.o -o "$d"/callback
check_stack "$d"/callback
"$d"/callback
../../fpp header library.fplus -o "$d"/fpp_abi.h
../../fpp shared library.fplus -o "$d"/libvalue.so
gcc -std=c11 -I"$d" consumer.c -L"$d" -lvalue -Wl,-rpath,"$d" -o "$d"/foreign
"$d"/foreign
echo "PASS ffi-both"
check_stack "$d"/libvalue.so
check_stack "$d"/foreign
check_stack "$d"/wave
check_stack "$d"/results
echo "PASS ELF stack and load segment checks"
cd "$root"
./fpp build compiler/fxx/tests/v14/generic.fplus --incremental --debug --stats -o "$d"/separate
"$d"/separate
./fpp build compiler/fxx/tests/v14/generic.fplus --incremental --debug --stats -o "$d"/cached
cmp "$d"/separate "$d"/cached
check_stack "$d"/separate
echo "PASS separate compilation cache"
./fpp run compiler/fxx/tests/v14/unsigned.fplus --cpu
./fpp run compiler/fxx/tests/v14/generic.fplus --cpu
echo "PASS release smoke"
cd "$root"
