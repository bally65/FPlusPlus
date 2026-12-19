#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
root=${0:A:h:h:h:h:h}
cd "$root"
out=${1:a}
mkdir "$out"
d=$(mktemp -d)
wave=examples/waves
dev=''
cleanup_test_device(){
  if [[ -n $dev ]];then xcrun simctl delete "$dev";fi
  rm -rf -- "$d"
}
trap 'cleanup_test_device' EXIT
print 'target,seed,hash,checked_values' > "$out/trials.csv"
for arch in arm64 x86_64;do
  ./fpp object "$wave/step.fplus" --target macos-$arch -o "$d/$arch.o"
  clang -std=c11 -arch "$arch" -O3 -ffp-contract=off "$wave/verify.c" "$d/$arch.o" -o "$d/run-$arch"
done
for type in wasm32 wasm32-simd;do
  ./fpp wasm "$wave/step.fplus" --target "$type" -o "$d/$type.wasm"
done
if [[ ${2:-} == --simulator ]];then
  ./fpp object "$wave/step.fplus" --target ios-simulator-arm64 -o "$d/ios.o"
  xcrun --sdk iphonesimulator clang -target arm64-apple-ios16.0-simulator -O3 -ffp-contract=off \
    "$wave/verify.c" "$d/ios.o" -o "$d/ios"
  runtime=${FPP_IOS_RUNTIME:-$(xcrun simctl list runtimes -j |python3 -c 'import json,sys;print([x["identifier"] for x in json.load(sys.stdin)["runtimes"] if x.get("isAvailable") and x.get("platform")=="iOS"][-1])')}
  dtype=${FPP_IOS_DEVICE:-$(xcrun simctl list runtimes -j |python3 -c 'import json,sys;print(next(x["identifier"] for r in json.load(sys.stdin)["runtimes"] if r["identifier"]==sys.argv[1] for x in r["supportedDeviceTypes"] if "iPhone" in x["name"]))' "$runtime")}
  dev=$(xcrun simctl create "FPP temporary check $$" "$dtype" "$runtime")
  print "$runtime $dtype" > "$out/simulator.txt"
fi
for seed in {1..10};do
  "$d/run-arm64" "$seed" > "$d/native"
  "$d/run-x86_64" "$seed" > "$d/rosetta"
  for type in wasm32 wasm32-simd;do
    node "$wave/verify.mjs" "$d/$type.wasm" "$seed" > "$d/$type"
  done
  checks=(native rosetta wasm32 wasm32-simd)
  if [[ -n $dev ]];then
    xcrun simctl spawn -s "$dev" "$d/ios" "$seed" > "$d/ios-out"
    checks+=(ios-out)
  fi
  for type in $checks;do
    cmp "$d/native" "$d/$type"
    awk -v name="$type" -v n=$seed 'BEGIN {OFS=","} $1=="PASS"&&$3==261120 {print name,n,$2,$3;ok=1}END{if(!ok)exit 2}' "$d/$type" >> "$out/trials.csv"
  done
  print -r -- "PASS $seed $checks"
done
