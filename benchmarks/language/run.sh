#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
here=${0:A:h}
root=${here:h:h}
llvm=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
gxx=${GXX:-g++-16}
export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-$(sw_vers -productVersion | cut -d. -f1-2)}
[[ $# == 1 ]] || { print -u2 "usage: run.sh NEW_RESULTS_DIRECTORY"; exit 2; }
out=${1:a}
cd "$here"
mkdir "$out"
d=$(mktemp -d "$out/temp.XXXXXXXX")
trap 'rm -rf -- "$d"' EXIT
cppflags=(-cpp)
flags=(-O3 -mcpu=native -fno-fast-math -ffp-contract=off)
{
  sysctl -n machdep.cpu.brand_string
  sw_vers
  uname -m
  "$root/fpp" --version
  for cmd in gfortran flang clang++ "$gxx" "$llvm/opt";do "$cmd" --version | sed -n 1p;done
  print -r -- "$flags"
  print 'OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1'
} > "$out/system.txt"
if [[ ${FPP_RUST:-0} == 1 ]];then
  rustc -vV >> "$out/system.txt"
  print 'Rust -C opt-level=3 -C target-cpu=native -C panic=abort' >> "$out/system.txt"
  rustc --edition=2021 --crate-type=lib -C opt-level=3 -C target-cpu=native -C panic=abort --emit=obj reference.rs -o "$d/r.o"
  cppflags+=(-DFPP_RUST)
fi
for name in map dot map64 gemm32 gemm64 gemm_tail batch bias permute;do
  case $name in
    map) src="$root/compiler/fxx/samples/map.fplus";;
    dot|gemm32|gemm64) src="$root/compiler/fxx/bench/v1/$name.fplus";;
    *) src="$PWD/$name.fplus";;
  esac
  "$root/fpp" kernel "$src" -o "$d/source.f90"
  sed "s/subroutine fplus(/subroutine gnu_$name(/" "$d/source.f90" > "$d/$name.f90"
  gfortran "$flags[@]" -c "$d/$name.f90" -o "$d/gnu_$name.o"
  "$root/fpp" object "$src" -o "$d/input.object"
  "$llvm/llvm-objcopy" --redefine-sym "_fplus=_llvm_$name" "$d/input.object" "$d/llvm_$name.o"
done
clang++ "$flags[@]" -std=c++17 -DPREFIX=c_ -DUSE_ACCELERATE -DACCELERATE_NEW_LAPACK -c extra.cpp -o "$d/c.o"
"$gxx" "$flags[@]" -std=c++17 -DPREFIX=g_ -c extra.cpp -o "$d/g.o"
gfortran "$flags[@]" "$cppflags[@]" -std=f2018 compare.f90 "$d"/*.o -framework Accelerate -o "$d/compare"
print 'trial,case,implementation,nonbinary,round,repeat_count,elements,microseconds,mismatches,max_abs' > "$out/raw.csv"
for trial in {1..10};do
  /usr/bin/time -l "$d/compare" "$trial" >> "$out/raw.csv" 2>"$out/trial-$trial.log" || {
    cat "$out/trial-$trial.log";exit 1
  }
  print "PASS $trial/10"
done
"$root/fpp" run "$here/summarize.fplus" --std=m1 --cpu --cache --deny-unsafe -- "$out"
