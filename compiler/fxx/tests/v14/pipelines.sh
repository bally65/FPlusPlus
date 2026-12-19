#!/bin/zsh -f
# Compare executable instruction streams for both LLVM verification policies.
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h:h:h}
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
ll=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
for file in samples/map.fplus ../../benchmarks/language/bias.fplus ../../benchmarks/language/batch.fplus \
           ../../benchmarks/language/permute.fplus bench/v1/gemm32.fplus;do
  modes=(--cpu)
  if [[ $file == bench/v1/gemm32.fplus && $OSTYPE == darwin* && $(sysctl -n hw.optional.arm.FEAT_SME 2>/dev/null) == 1 ]];then
    modes+=(--sme)
  fi
  for mode in $modes; do
    for policy in 0 1;do
      FPP_VERIFY_EACH=$policy ./fpp object "$file" "$mode" -o "$d/code.o"
      "$ll/llvm-objdump" -d --mattr=+sme "$d/code.o" |sed -n '/Disassembly of section/,$p' > "$d/code-$policy"
      [[ -s "$d/code-$policy" ]]
    done
    cmp "$d/code-0" "$d/code-1"
    print -r -- "PASS ${file:t} $mode $(shasum -a 256 "$d/code-0" |awk '{print $1}')"
  done
done
