#!/bin/zsh -f
# Each reported trial is a fresh process using the same independently built executable.
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h:h:h}
p="$PWD/tests/v14"
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
print 'case,backend,trial,executable_bytes,stdout_sha256'
for sample in numeric tensors integers recursive control text containers records json_cases dynamic seven;do
  for mode in cpu llvm;do
    ./fpp build "$p/$sample.fplus" --"$mode" -o "$d/app"
    bytes=$(stat -f '%z' "$d/app")
    for i in {1..10};do
      "$d/app" > "$d/text"
      if [[ $i == 1 && $mode == cpu ]];then cp "$d/text" "$d/first";fi
      cmp "$d/first" "$d/text"
      digest=$(shasum -a 256 "$d/text" |awk '{print $1}')
      print -r -- "$sample,$mode,$i,$bytes,$digest"
    done
  done
done
