#!/bin/zsh -f
# Compile both the generated program and its operating system boundary.
emulate -LR zsh
setopt errexit nounset pipefail
here=${0:A:h}
root=${here:h:h:h}
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export FPLUS_BUILD_DIR="$work/cache" TSAN_OPTIONS=halt_on_error=1
cd "$root"
# Use the same large-aggregate ABI as the compiler being instrumented.
provider=(--cpu)
if [[ $OSTYPE == darwin* ]];then provider=(--llvm);fi
./fpp emit "$here/litmus.fplus" --std=m1 --system "$provider[@]" -o "$work/order.f90"
./fpp emit "$here/../language/cancel.fplus" --std=m1 --system "$provider[@]" -o "$work/cancel.f90"
cd "$work"
flags=(-fsanitize=thread -g -O1 -fno-omit-frame-pointer -pthread)
if [[ $OSTYPE == darwin* ]];then
  ll=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
  runtime=$(flang -print-file-name=libflang_rt.runtime.a)
  cc="$ll/clang"
else
  cc=${CC:-gcc}
fi
"$cc" -std=c11 -Wall -Wextra -Werror "$flags[@]" -c "$root/compiler/fxx/src/system/runtime.c" -o runtime.o
for target in order cancel;do
  if [[ $OSTYPE == darwin* ]];then
    flang -O1 -g -ffp-contract=off -fno-fast-math -S -emit-llvm "$target.f90" -o generated.ll
    sed -E '/^define /s/ #([0-9]+)/ sanitize_thread #\1/' generated.ll > marked.ll
    "$ll/opt" '-passes=verify,tsan-module,function(tsan),verify' -S marked.ll -o checked.ll
    checks=$(grep -cE 'call.*@__tsan_(read|write)' checked.ll)
    (( checks>10 ))
    "$ll/llc" -O1 -filetype=obj checked.ll -o code.o
    "$cc" "$flags[@]" code.o runtime.o "$runtime" -lm -o "$target"
  else
    "${FC:-gfortran}" -std=f2018 -frecursive -fno-fast-math -ffp-contract=off "$flags[@]" -c "$target.f90" -o code.o
    checks=$(nm -u code.o | grep -cE '__tsan_(read|write)')
    (( checks>0 ))
    "${FC:-gfortran}" "$flags[@]" code.o runtime.o -o "$target"
  fi
  if [[ $target == order ]];then
    ./order 1000 > counts
    awk 'NR==1||NR==7||NR==19 {if($1!=0)exit 1} {s+=$1} END{if(NR!=24||s!=3000)exit 1}' counts
  else
    ./cancel 32 > events
    grep -Eq 'CANCEL-OK +32' events
  fi
  print "PASS M1 TSan $target $checks instrumented memory access calls or symbols"
done
