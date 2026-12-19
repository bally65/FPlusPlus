#!/bin/zsh -f
# Keep every generated array and build product in a fresh, ignored directory.
set -euo pipefail
cd "${0:A:h:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
unset FPP_CACHE_DIR FPP_ANE_ROWS
export OMP_WAIT_POLICY=PASSIVE
mkdir -p build
work=$(mktemp -d "$PWD/build/bench.XXXXXXXX")
print -r -- "Local benchmark directory $work"
scripts="$PWD/compiler/fxx"
"$scripts/bench/v12/setup.sh" "$work/input"
"$scripts/bench/v12/run.sh" "$work/input" "$work/results"
"$scripts/tests/v13/cache/time.sh" "$work/input/dense1024" "$work/input/dense1024.x" "$work/cache"
cp "$work/cache/times.csv" "$work/results/cache.csv"
./fpp run benchmarks/summarize.fplus --std=m1 --cache --deny-unsafe -- "$work/results"
