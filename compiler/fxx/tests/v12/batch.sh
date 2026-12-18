#!/bin/zsh
set -eu
root=${1:A}
cd ${0:A:h:h:h}
d=$(mktemp -d "$root/verify.XXXXXXXX")
D=$root/dense1024
"$root/make" "$d/other" <<< '1024 1024 1024 518801 0'
"$D/fxauto" "$d/other.x" "$d/chk" 1 triple
cat "$root/dense1024.x" "$d/other.x" "$root/dense1024.x" > "$d/in"
cat "$root/dense1024.answer" "$d/chk" "$root/dense1024.answer" > "$d/ref"
"$D/fxauto" "$d/in" "$d/batch" batch
cmp "$d/batch" "$d/ref"
echo 'PASS batch vs verified outputs'
head -c 17 "$d/in" > "$d/bad"
if "$D/fxauto" "$d/bad" "$d/wrong" 1 2>"$d/rejected";then exit 1;fi
grep -q 'wrong FP32 file size' "$d/rejected"
echo 'PASS invalid size'
echo 'x = input(1024,1024)
w = input(1024,1024)
export(relu(x @ w))' > "$d/invalid.fplus"
if ./fpp adaptive "$d/invalid.fplus" --weights "$root/dense1024.w" -o "$d/no" 2>"$d/rejected";then exit 1;fi
grep -q 'expects export' "$d/rejected"
echo 'PASS unsupported expression'
