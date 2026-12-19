#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
here=${0:A:h}
root=${here:h:h}
llvm=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
crt=$("$llvm/clang" -print-resource-dir)/lib/darwin/libclang_rt.osx.a
gxx=${GXX:-g++-16}
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-$(sw_vers -productVersion | cut -d. -f1-2)}
export OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
(( $#>=1 )) || { print -ru2 'run.sh NEW_OUTPUT_DIRECTORY [32 64 128 ...]';exit 2; }
out=${1:a}
shift
mkdir "$out"
d=$(mktemp -d "$out/build.XXXXXXXX")
trap 'rm -rf -- "$d"' EXIT
cd "$here"
orders=( "$@" )
if (( $#orders==0 ));then orders=(32 64 96 128 160 256 384 512 768 1024 1536 2048 3072 4096 6144 8192);fi
trials=${FPP_TRIALS:-10}
maximum=${FPP_FULL_ORDER:-2048}
seven=${FPP_COMPARE_SME7:-0}
[[ $seven == 0 || $seven == 1 ]] || exit 2
if [[ $seven == 1 && $# == 0 ]];then orders=(64 128 256 512 768 1024 1536 2048 3072 4096 6144 8192);fi
flags=(-O3 -mcpu=native -fno-fast-math -ffp-contract=off)
{
  sysctl -n machdep.cpu.brand_string
  sw_vers
  uname -m
  "$root/fpp" --version
  for cmd in gfortran flang clang++ "$gxx" "$llvm/opt";do "$cmd" --version | sed -n 1p;done
  print -r -- "$flags"
  print -r -- "FPP_SME_PANEL=${FPP_SME_PANEL:-default} FPP_SME_COLUMNS=${FPP_SME_COLUMNS:-default} FPP_SME_PACK_B=${FPP_SME_PACK_B:-default}"
  print -r -- "FPP_COMPARE_SME7=$seven"
  print -r -- "OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 trials=$trials maximum=$maximum"
} > "$out/system.txt"
print 'order,trial,method,round,repeats,microseconds,transpose_us,checked_values' > "$out/raw.csv"
print 'order,data,method,fp32_reference,bit_mismatches,vs_accelerate,fp64_samples,max_absolute,max_normalized,relative_frobenius_sample' > "$out/error.csv"
for n in $orders;do
  [[ $n == <-> ]] && (( n>=32 && n<=8192 && n%32==0 )) || { print -u2 'expected multiples of 32 in 32..8192';exit 2; }
  full=.false.
  if ((n<=maximum));then full=.true.;fi
  print -r -- "integer,parameter :: n=$n" > "$d/matrix_size.inc"
  print -r -- "logical,parameter :: full=$full" >> "$d/matrix_size.inc"
  if ((seven));then
    ((n%64==0)) || { print -ru2 'SME seven-product sizes must be divisible by 64';exit 2; }
    print 'logical,parameter :: sme7=.true.' >> "$d/matrix_size.inc"
    half=$((n/2))
    print "a=input($half,$half)\nb=input($half,$half)\nexport(a@b)" >"$d/small.fplus"
    "$root/fpp" object "$d/small.fplus" --sme-strided -o "$d/half.obj"
    "$llvm/llvm-objcopy" --redefine-sym "_fplus=_sme_block" "$d/half.obj" "$d/half.o"
  else
    print 'logical,parameter :: sme7=.false.' >> "$d/matrix_size.inc"
  fi
  for mode in standard seven_s seven_w tile prepacked scaled_s scaled_w;do
    case $mode in
      standard|tile) op='a @ b';;
      seven_s) op='strassen(a,b)';;
      seven_w) op='winograd(a,b)';;
      scaled_s) op='scaled_strassen(a,b)';;
      scaled_w) op='scaled_winograd(a,b)';;
      prepacked) op='transpose(a) @ b';;
    esac
    print "a=input($n,$n)\nb=input($n,$n)\nexport($op)" > "$d/$mode.fplus"
    if [[ $mode == tile || $mode == prepacked ]];then
      "$root/fpp" object "$d/$mode.fplus" --sme -o "$d/source.obj"
      "$llvm/llvm-objcopy" --redefine-sym "_fplus=_$mode" "$d/source.obj" "$d/$mode.o"
      "$llvm/llvm-objdump" -d --mattr=+sme "$d/$mode.o" >"$d/dis"
      grep -q 'fmopa' "$d/dis"
    else
      "$root/fpp" kernel "$d/$mode.fplus" -o "$d/host.f90"
      sed "s/subroutine fplus(/subroutine $mode(/" "$d/host.f90" > "$d/$mode.f90"
      gfortran "$flags[@]" -c "$d/$mode.f90" -o "$d/$mode.o"
    fi
  done
  clang++ "$flags[@]" -std=c++17 -DORDER=$n -DNAME=clang_tile -c tile.cpp -o "$d/clang.o"
  "$gxx" "$flags[@]" -std=c++17 -DORDER=$n -DNAME=gcc_tile -c tile.cpp -o "$d/gcc.o"
  gfortran "$flags[@]" -std=f2018 -I"$d" -I"$root/compiler/fxx/src/runtime" driver.f90 "$d"/*.o "$crt" \
      -framework Accelerate -o "$d/measure"
  "$d/measure" 1 check >>"$out/error.csv" 2>"$out/flags-$n.txt" || { cat "$out/flags-$n.txt";exit 1; }
  for trial in {1..$trials};do
    /usr/bin/time -l "$d/measure" "$trial" >> "$out/raw.csv" 2>"$out/order-$n-$trial.log" || {
      cat "$out/order-$n-$trial.log"; exit 1
    }
  done
  print -r -- "PASS $n x $n, $trials launches"
done
