#!/bin/zsh -f
# macOS Intel CPU hosts. Rosetta translates x86-64 machine code on M-series machines.
emulate -LR zsh
setopt errexit nounset pipefail
[[ $(uname -s) == Darwin ]] || { print -ru2 "macOS required"; exit 2; }
: ${FC_INTEL:?Set FC_INTEL to a macOS x86-64 GNU Fortran compiler}
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
cd "${0:A:h:h:h:h:h}"
export FPLUS_BUILD_DIR="$d/intel"
export FC="${FC_INTEL:a}"
export PATH="${FC:h}:$PATH"
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-13.0}
export SDKROOT=${SDKROOT:-$(xcrun --sdk macosx --show-sdk-path)}
unset FPLUS_PACKAGE_DIR FPLUS_LSP_OVERLAY FPLUS_MODULE_DIR
"$FC" --version |head -1
[[ $("$FC" -dumpmachine) == x86_64-apple-darwin* ]] || exit 2
print "macOS $(sw_vers -productVersion), host $(uname -m), target $("$FC" -dumpmachine)"
machine() {
  local archs=$(/usr/bin/lipo -archs "$1")
  [[ $archs == x86_64 ]] || { print -ru2 "Expected a thin x86-64 binary, got $archs"; return 1; }
}
suite=compiler/fxx/tests/v14
./fpp check "$suite/axis.fplus" --deny-unsafe
machine "$(./fpp compiler-path)"
print "PASS x86-64 compiler"
if ./fpp check examples/interop/use_c.fplus --deny-unsafe >"$d/notallowed" 2>&1;then exit 1;fi
grep -q FPP1404 "$d/notallowed"
print "PASS rejected native boundary"
for app in control fields integers generic recursive unsigned tensors containers axis lanes tensor_paths science;do
  extra=()
  if [[ $app == science ]];then extra=(--science);fi
  ./fpp build "$suite/$app.fplus" --debug "$extra[@]" -o "$d/$app"
  machine "$d/$app"
  for n in 5 6 7 8 9 15 16 17 31 33;do
    args=()
    case $app in
      axis) args=("$n" 11 -1);;
      tensor_paths) args=("$n" 9);;
      lanes) args=("$n");;
      science) args=("$n");;
    esac
    /usr/bin/arch -x86_64 "$d/$app" "$args[@]" > "$d/result"
    [[ -s "$d/result" ]]
  done
  print "PASS x86-64 $app x10"
done
cp -R examples/local_packages/app "$d/app"
./fpp pack examples/local_packages/units --registry "$d/catalog"
./fpp pack examples/local_packages/geometry --registry "$d/catalog"
./fpp vendor "$d/app" --registry "$d/catalog"
mv "$d/catalog" "$d/offline"
./fpp verify "$d/app"
./fpp build "$d/app/main.fplus" --locked --offline --incremental --jobs 2 --cache -o "$d/one"
./fpp build "$d/app/main.fplus" --locked --offline --incremental --jobs 2 --cache --stats -o "$d/two" 2>"$d/stats"
grep -q "project cache hit" "$d/stats"
cmp "$d/one" "$d/two"
machine "$d/two"
"$d/two"
print "PASS x86-64 offline packages, parallel build, identical cache hit"
./fpp bootstrap --keep "$d/stages"
for stage in stage1 stage2 stage3;do machine "$d/stages/$stage";done
./fpp build "$suite/range64.fplus" --cpu -o "$d/loops"
machine "$d/loops"
"$d/loops" 9007199254740993 9007199254741002 3 4 > "$d/range"
tr -d ' ' < "$d/range" > "$d/plain"
printf '%s\n' 9007199254740993 9007199254740996 9007199254740999 9007199254740999 3 > "$d/expected"
cmp "$d/plain" "$d/expected"
print "PASS signed i64 range"
./fpp self verify
./fpp self build compiler/fxx/tools/bootstrap/summary.fplus -o "$d/summary"
machine "$d/summary"
printf '1\n2\n3\n4\n5\n' > "$d/input.txt"
"$d/summary" "$d/input.txt" > "$d/out.txt"
grep -q sum=15 "$d/out.txt"
print "PASS standalone compiler built x86-64 statistics application"
/bin/sh compiler/fxx/tests/platform/host_cache.sh "$d/host-cache"
print "PASS macOS Intel CPU host and three x86-64 bootstrap stages"
