#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h}
mkdir -p build
clang -std=c11 -O2 -Wall -Wextra -c counters.c -o build/counters.o
clang -dynamiclib build/counters.o -o build/counters.dylib
for b in cpu llvm; do
  ../../../fpp build infer.fplus --autodiff --"$b" --link "$PWD/build/counters.o" -o "$PWD/build/$b"
done
