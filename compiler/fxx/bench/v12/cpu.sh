#!/bin/zsh
# Run the same 1.0 timing driver, replacing the F++ route; include direct ordered dot.
set -eu
cd ${0:A:h:h:h}
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
source src/optimize.sh
d=build/v12/cpu
mkdir -p $d
flags=(-O3 -mcpu=native -ffp-contract=off -fno-fast-math)
for k in map dot gemm32 gemm64;do
  src=bench/v1/$k.fplus
  [[ $k == map ]] && src=samples/map.fplus
  if [[ $k == dot ]];then
    ./fpp ir "$src" -o "$d/dot.raw.ll"
    sed -i '' 's/@fplus(/@f_dot(/' "$d/dot.raw.ll"
    llvm_optimize "$d/dot.raw.ll" "$d/dot.ll"
    llvm_object "$d/dot.ll" "$d/dot.o"
    continue
  fi
  ./fpp kernel "$src" -o "$d/$k.f90"
  sed -i '' "s/subroutine fplus(/subroutine f_${k}(/" "$d/$k.f90"
  llvm_lower "$d/$k.f90" "$d/$k.raw.ll"
  llvm_optimize "$d/$k.raw.ll" "$d/$k.ll"
  llvm_object "$d/$k.ll" "$d/$k.o"
done
./fpp ir samples/map.fplus -o "$d/raw.ll"
sed -i '' 's/@fplus(/@ir_map(/' "$d/raw.ll"
llvm_optimize "$d/raw.ll" "$d/ir.ll"
llvm_object "$d/ir.ll" "$d/ir.o"
clang++ -std=c++17 "$flags[@]" -DPREFIX=c_ -c bench/v1/cpp.cpp -o "$d/clang.o"
"${GXX:-g++-16}" -std=c++17 "$flags[@]" -DPREFIX=g_ -c bench/v1/cpp.cpp -o "$d/gcc.o"
gfortran "$flags[@]" bench/v1/driver.f90 "$d"/{map,gemm32,gemm64,dot,ir,clang,gcc}.o -o "$d/compare"
for i in 1 2 3; do
  "$d/compare" > "$d/cpu$i.csv" 2>"$d/cpu$i.log" || { cat "$d/cpu$i.log";exit 1; }
  grep -F 'F++ ' "$d/cpu$i.log"
done
