#!/bin/zsh -f
# Compare two local build directories, using one linked test driver per layout.
# Folders contain adaptive/ and hybrid/ bundles, named as in apple.sh.
emulate -LR zsh
setopt errexit nounset pipefail
(( $#==4 )) || { print -u2 'usage: paired.sh OLD_ROOT NEW_ROOT INPUT NEW.csv';exit 2; }
before=${1:A}
after=${2:A}
input=${3:A}
out=${4:a}
[[ -f "$input" && ! -e $out && ! -L $out ]] || exit 2
tmp=$(mktemp -d "${out:h}/.paired.XXXXXXXX")
trap 'rm -r -- "$tmp"' EXIT
export OMP_WAIT_POLICY=PASSIVE
print 'layout,pair,position,exporter,iteration,load_us,call_us,words' > "$tmp/result"
for mode in adaptive hybrid;do
  for folder in "$after" "$before";do
    (cd "$folder/$mode";shasum -a 256 -c --quiet model.sha256)
  done
  d="$after/$mode"
  for name in weights.bin device.shape gpu.metallib fxproj.mlpackage/Data/com.apple.CoreML/weights/weight.bin;do
    cmp "$d/$name" "$before/$mode/$name"
  done
  # The old model records coremltools conversion metadata. Compare every
  # instruction after removing only this non-executable provenance record.
  sed '/^\[buildInfo = /d' "$before/$mode/fxproj.mlmodelc/model.mil" > "$tmp/old.mil"
  sed '/^\[buildInfo = /d' "$after/$mode/fxproj.mlmodelc/model.mil" > "$tmp/new.mil"
  grep -q 'func main' "$tmp/new.mil"
  cmp "$tmp/old.mil" "$tmp/new.mil"
  flags=()
  parts=(part all)
  if [[ $mode == hybrid ]];then flags=(-DFIXED);parts=(cpu full);fi
  gfortran -O3 -mcpu=native -fno-fast-math -ffp-contract=off -fopenmp "$flags[@]" -I "$d" \
    "${0:A:h}/projection.F90" "$d/$parts[1].o" "$d/$parts[2].o" "$d"/{engine,devices,objc_rt}.o \
    -framework Foundation -framework Metal -Wl,-needed_framework,CoreML -o "$tmp/probe"
  for pair in {1..16};do
    order=(old new)
    if (( pair % 4 == 2 || pair % 4 == 3 ));then order=(new old);fi
    for pos in 1 2;do
      dir="$before"
      if [[ $order[$pos] == new ]];then dir="$after";fi
      "$tmp/probe" "$dir/$mode" "$input" > "$tmp/current"
      [[ $(wc -l < "$tmp/current") -eq 24 ]]
      sed "s/^/$mode,$pair,$pos,$order[$pos],/" "$tmp/current" >> "$tmp/result"
    done
  done
done
ln "$tmp/result" "$out"
print "PASS 16 pairs per layout, 3 warm-ups plus 21 measured calls, all outputs checked"
