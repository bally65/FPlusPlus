#!/bin/zsh
set -eu
cd ${0:A:h:h:h}
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
D=build/v1/bench
mkdir -p $D
llvm=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
gcc=${GXX:-g++-16}
flags=(-O3 -mcpu=native -fno-fast-math -ffp-contract=off)
for k in map dot gemm32 gemm64; do
  src=bench/v1/$k.fplus
  [[ $k == map ]] && src=samples/map.fplus
  ./fpp kernel $src -o "$D/$k.f90"
  sed "s/subroutine fplus(/subroutine f_${k}(/" "$D/$k.f90" >"$D/n_$k.f90"
  gfortran "$flags[@]" -c "$D/n_$k.f90" -o "$D/$k.o"
done
./fpp ir samples/map.fplus -o "$D/map.ll"
sed 's/@fplus(/@ir_map(/' "$D/map.ll" >"$D/ir.ll"
"$llvm/opt" -O3 -mcpu=native -mtriple=arm64-apple-macosx27.2.0 "$D/ir.ll" -o "$D/map.bc"
"$llvm/llc" -O3 -mcpu=native -filetype=obj "$D/map.bc" -o "$D/ir.o"
clang++ -std=c++17 "$flags[@]" -DPREFIX=c_ -c bench/v1/cpp.cpp -o "$D/clang.o"
"$gcc" -std=c++17 "$flags[@]" -DPREFIX=g_ -c bench/v1/cpp.cpp -o "$D/gcc.o"
gfortran "$flags[@]" bench/v1/driver.f90 $D/{map,gemm32,gemm64,dot,ir,clang,gcc}.o -o "$D/test"
"$D/test" >"$D/timing.csv"
