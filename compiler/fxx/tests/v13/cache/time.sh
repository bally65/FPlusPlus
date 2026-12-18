#!/bin/zsh
# Time complete process launches. Each pair starts with an empty plan directory.
set -eu
zmodload zsh/datetime
(( $# == 3 )) || { print -u2 'usage: time.sh bundle input.f32 NEW_DIR';exit 2; }
bundle=${1:A};input=${2:A};d=${3:A}
mkdir "$d"
export OMP_WAIT_POLICY=PASSIVE OMP_NUM_THREADS=4
print "pair,phase,wall_ms" > "$d/times.csv"
for i in {1..3};do
  export FPP_CACHE_DIR="$d/cache$i"
  mkdir "$FPP_CACHE_DIR"
  for mode in cold warm;do
    pref="$d/$i-$mode"
    start=$EPOCHREALTIME
    "$bundle/fxauto" "$input" "$pref.f32" 1 >"$pref.log" 2>&1
    elapsed=$((1000.0*(EPOCHREALTIME-start)))
    grep -q 'bitwise PASS' "$pref.log"
    if [[ $mode == cold ]];then
      grep -q 'cache MISS' "$pref.log"
    else
      grep -q 'cache HIT (bitwise validated)' "$pref.log"
      cmp "$pref.f32" "$d/$i-cold.f32"
    fi
    printf '%d,%s,%.3f\n' "$i" "$mode" "$elapsed" >>"$d/times.csv"
  done
done
cat "$d/times.csv"
