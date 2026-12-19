#!/bin/zsh -f
# Recreate synthetic projections locally. No trained weights or model downloads.
emulate -LR zsh
setopt errexit nounset pipefail
cd "${0:A:h:h:h}"
[[ $OSTYPE == darwin* && $(uname -m) == arm64 ]] || { print -u2 'requires Apple Silicon';exit 2; }
(( $#<=1 )) || { print -u2 'usage: apple.sh [PREVIOUS_SOURCE_ROOT]';exit 2; }
d=$(mktemp -d "${TMPDIR:-/tmp}/fpp-apple.XXXXXXXX")
d=${d:A}
trap 'rm -r -- "$d"' EXIT
export OMP_WAIT_POLICY=PASSIVE
gfortran -O2 compiler/fxx/bench/v11/make.f90 -o "$d/make"
"$d/make" "$d/sample" <<< '1024 1024 1024'
src="$PWD/compiler/fxx/samples/dense1024.fplus"
old=${1:-}
for api in hybrid adaptive;do
  app=fxtri
  if [[ $api == adaptive ]];then app=fxauto;fi
  new="$d/native-$api"
  CORE_PY=/no-python ./fpp "$api" "$src" --weights "$d/sample.weights" -o "$new" > "$new.log"
  (cd "$new";shasum -a 256 -c --quiet model.sha256)
  "$new/$app" "$d/sample.input" "$new.out" 3
  [[ $(wc -c < "$new.out") -eq 4194304 ]]
  if [[ $api == adaptive ]];then
    "$new/$app" "$d/sample.input" "$new.forced" 1 triple
    cmp "$new.out" "$new.forced"
  fi
  if [[ -n $old ]];then
    base="$d/previous-$api"
    "$old/fpp" "$api" "$src" --weights "$d/sample.weights" -o "$base" > "$base.log"
    "$base/$app" "$d/sample.input" "$base.out" 3
    cmp "$base.out" "$new.out"
    weight=fxproj.mlpackage/Data/com.apple.CoreML/weights/weight.bin
    cmp "$base/$weight" "$new/$weight"
    grep '^operation:' "$base.log" > "$base.ops"
    grep '^operation:' "$new.log" > "$new.ops"
    cmp "$base.ops" "$new.ops"
    if [[ $api == adaptive ]];then cmp "$base/placement.txt" "$new/placement.txt";fi
  fi
  shasum -a 256 "$new.out" |cut -c1-64
done
cmp "$d/native-hybrid.out" "$d/native-adaptive.out"
print 'PASS 1024 x 1024 FP32 projections with a shared synthetic input'
