#!/bin/zsh -f
# Exercise both sides of the bridge. Instrument generated Fortran IR explicitly:
# selecting a sanitizer at final link alone does not instrument a Fortran object.
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h:h:h}
ll=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
if [[ $OSTYPE == darwin* ]];then
  export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-$(sw_vers -productVersion |cut -d. -f1-2)}
fi
export TSAN_OPTIONS=halt_on_error=1 ASAN_OPTIONS=halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1
export FPLUS_RUNTIME="$PWD/src/runtime" FPLUS_STDLIB="$PWD/stdlib"
export FPLUS_BUILD_DIR="$d/compiled"
./fpp check tests/system/thread_cases.fplus
front=$(./fpp compiler-path)
export FPLUS_SYSTEM=1
if [[ $(uname -m) == (arm64|aarch64) ]];then export FPLUS_FLANG_ARM_ABI=1;fi
runtime=$(flang -print-file-name=libflang_rt.runtime.a)
[[ -e "$runtime" ]] || {print -u2 'Flang runtime archive required'; exit 2;}
cc="$ll/clang"
"$cc" --version |head -1
flang --version|head -1
for name in thread_cases memory_cases scoped;do
  "$front" "$PWD/tests/system/$name.fplus" cpu "$d/$name.f90" "$d/empty"
  flang -O1 -g -ffp-contract=off -fno-fast-math -module-dir "$d" -S -emit-llvm "$d/$name.f90" -o "$d/$name.ll"
done
for mode in address thread;do
  checks=$mode
  if [[ $mode == address ]];then checks=address,undefined; passes='asan'; else passes='tsan-module,function(tsan)';fi
  flags=(-g -O1 -fno-omit-frame-pointer -fsanitize=$checks -pthread)
  "$cc" -std=c11 -Wall -Wextra -Werror "$flags[@]" -c src/system/runtime.c -o "$d/runtime.o"
  "$cc" -std=c11 -Wall -Wextra -Werror "$flags[@]" "$d/runtime.o" tests/system/native.c -o "$d/native"
  print "C boundary $checks"
  "$d/native" "${FPP_SAN_ROUNDS:-50}"
  for name in thread_cases memory_cases scoped;do
    # Retain the original function attributes and IR metadata. Annotate
    # definitions only. The verifier rejects an unexpected syntax change.
    sed -E "/^define /s/ #([0-9]+)/ sanitize_$mode #\\1/" "$d/$name.ll" > "$d/marked.ll"
    grep -q "^define .*sanitize_$mode" "$d/marked.ll"
    "$ll/opt" "-passes=verify,$passes,verify" -S "$d/marked.ll" -o "$d/checked.ll"
    if [[ $mode == thread ]];then
      count=$(grep -cE 'call.*@__tsan_(read|write)' "$d/checked.ll")
    else
      count=$(grep -cE 'call.*@__asan_report_(load|store)' "$d/checked.ll")
    fi
    (( count>10 )) || { print -u2 'missing instrumentation';exit 1; }
    "$ll/llc" -O1 -filetype=obj "$d/checked.ll" -o "$d/kernel.o"
    "$cc" "$flags[@]" "$d/kernel.o" "$d/runtime.o" "$runtime" -lm -o "$d/test"
    for step in {1..10};do
      "$d/test" $((1+step%8)) 4096 >"$d/output"
      grep -q -- '-pass' "$d/output"
    done
    print "PASS $name $mode $count inserted access checks, 10 runs"
  done
done
