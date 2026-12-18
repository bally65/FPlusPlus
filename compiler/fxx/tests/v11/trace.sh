#!/bin/zsh
set -eu
d=${1:A}; input=${2:A}; prefix=${3:A}
xcrun xctrace record --template 'Core ML' --no-prompt --time-limit 18s --output "$prefix.trace" \
  --target-stdout "$prefix.log" --launch -- "$d/fxtri" "$input" "$prefix.bin" 640 || [[ -d "$prefix.trace" ]]
grep -Eq 'bitwise PASS +640 ' "$prefix.log"
for key in ane-hw-intervals metal-gpu-intervals time-profile; do
  xcrun xctrace export --input "$prefix.trace" --xpath "/trace-toc/run[@number=\"1\"]/data/table[@schema=\"$key\"]" >"$prefix-$key.xml"
done
python3 "${0:A:h}/trace.py" "$prefix" "$prefix-events.csv"
