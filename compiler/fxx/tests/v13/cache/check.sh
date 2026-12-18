#!/bin/zsh
# Usage: check.sh [path/to/model path/to/input.f32]
# With no arguments build fresh dense1024 assets under a build/ scratch directory.
set -eu
if (( $# == 2 )); then
  bundle=${1:A}
  input=${2:A}
elif (( $# != 0 )); then
  print -u2 'usage: check.sh [bundle input.f32]'
  exit 2
fi
cd ${0:A:h:h:h:h}
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
mkdir -p build/v13
d=$(mktemp -d "$PWD/build/v13/cache-test.XXXXXXXX")
print "Test directory: $d"
if (( $# == 0 )); then
  gfortran -O2 bench/v12/data.f90 -o "$d/make"
  "$d/make" "$d/data" <<< '1024 1024 1024 27911 0'
  ./fpp adaptive samples/dense1024.fplus --weights "$d/data.w" -o "$d/model"
  input="$d/data.x"
else
  # Tests tamper only with a disposable local manifest.
  cp -R "$bundle" "$d/model"
fi
export OMP_WAIT_POLICY=PASSIVE OMP_NUM_THREADS=4
unset FPP_CACHE_DIR
cache="$d/plan cache"
mkdir -p "$cache"
function cache_test_run {
  "$d/model/fxauto" "$input" "$d/$1.bin" 1 >"$d/$1.log" 2>&1
  grep -q 'bitwise PASS' "$d/$1.log"
  if [[ "$1" != 'reference' ]]; then
    cmp "$d/reference.bin" "$d/$1.bin"
  fi
}
cache_test_run reference
if grep -q 'F++ cache' "$d/reference.log"; then exit 1; fi
export FPP_CACHE_DIR="$cache"
cache_test_run cold
grep -q 'cache MISS' "$d/cold.log"
cache_test_run warm
grep -q 'cache HIT (bitwise validated)' "$d/warm.log"
plans=("$cache"/*.plan(N))
(( ${#plans} == 1 ))
(( $(wc -c < "$plans[1]") == 160 ))
print 'PASS disabled, cold, warm, byte-identical output'
# Flip one byte while keeping the size constant; then exercise a truncated record.
print -rn 'X' | dd of="$plans[1]" bs=1 seek=67 conv=notrunc 2>/dev/null
cache_test_run changed
grep -q 'cache MISS' "$d/changed.log"
print -r 'truncated' >"$plans[1]"
cache_test_run truncated
grep -q 'cache MISS' "$d/truncated.log"
cache_test_run recovered
grep -q 'cache HIT' "$d/recovered.log"
print 'PASS same-size corruption, truncation and repair'
export OMP_NUM_THREADS=2
cache_test_run different_threads
grep -q 'cache MISS' "$d/different_threads.log"
plans=("$cache"/*.plan(N))
(( ${#plans} == 2 ))
export OMP_NUM_THREADS=4
cache_test_run restored
grep -q 'cache HIT' "$d/restored.log"
print 'PASS OpenMP option key isolation'
export FPP_CACHE_DIR="$d/not-created"
cache_test_run missing
grep -q 'cache write skipped' "$d/missing.log"
[[ ! -e "$FPP_CACHE_DIR" ]]
export FPP_CACHE_DIR="$cache"
print 'invalid row' >>"$d/model/model.sha256"
cache_test_run stale
grep -q 'cache bypass' "$d/stale.log"
leftovers=("$cache"/*.tmp.*(N))
(( ${#leftovers} == 0 ))
print 'PASS missing directory, stale manifest and no temporary remnants'
