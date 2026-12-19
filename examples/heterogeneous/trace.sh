#!/bin/zsh -f
# Run a single local process and attach only to its PID. The raw Instruments
# trace is private. Export just the two tables to a new local directory.
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h}
[[ $# == 7 ]] || { print -u2 'usage: trace.sh NEW_PREFIX MODEL DATA GPU_ROWS CORE_ROWS SERIAL REPEATS'; exit 2; }
prefix=${1:A}
[[ ! -e "$prefix.trace" && ! -e "$prefix.pid" ]] || exit 2
mkdir -p "$prefix:h"
exe=${VISION_BUILD_DIR:-$PWD/build}/classify
"$exe" "${2:A}" "${3:A}" "$4" "$5" "$7" 1 50 1 "$6" 5500 >"$prefix.out" 2>"$prefix.err" &
proc=$!
echo "$proc" > "$prefix.pid"
trace_rc=0
xcrun xctrace record --template 'Core ML' --no-prompt --time-limit 20s --output "$prefix.trace" --attach "$proc" >"$prefix.log" 2>&1 || trace_rc=$?
wait "$proc"
if (( trace_rc!=0 )); then tail -10 "$prefix.log" >&2;exit "$trace_rc";fi
grep '^measured' "$prefix.out"
for key in ane-hw-intervals metal-gpu-intervals;do
  xcrun xctrace export --input "$prefix.trace" --xpath "/trace-toc/run[@number=\"1\"]/data/table[@schema=\"$key\"]" > "$prefix-$key.xml"
done
python3 overlap.py "$prefix"
