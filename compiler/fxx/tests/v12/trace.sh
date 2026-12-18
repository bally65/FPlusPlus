#!/bin/zsh
# Attach to an already started native process; include Core ML model registration in the trace.
set -eu
d=${1:A}; input=${2:A}; prefix=${3:A}
OMP_WAIT_POLICY=PASSIVE FPP_ATTACH=1 "$d/fxauto" "$input" "$prefix.bin" 320 triple >"$prefix.log" &
pid=$!
sleep 0.4
xcrun xctrace record --template 'Core ML' --no-prompt --time-limit 23s --output "$prefix.trace" --attach "$pid" || [[ -d "$prefix.trace" ]]
wait "$pid"
grep -Eq 'bitwise PASS +320 ' "$prefix.log"
for key in ane-hw-intervals metal-gpu-intervals time-profile; do
  xcrun xctrace export --input "$prefix.trace" --xpath "/trace-toc/run[@number=\"1\"]/data/table[@schema=\"$key\"]" >"$prefix-$key.xml"
done
python3 "${0:A:h}/trace.py" "$prefix" "$prefix-events.csv"
