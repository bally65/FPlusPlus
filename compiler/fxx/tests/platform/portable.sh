#!/bin/sh
# Linux host smoke. Intended for either a full host or an isolated guest.
set -eu
cd "$(dirname "$0")/../../../.."
root=$(pwd)
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
export GCC_COLORS= TMPDIR="$d" FPLUS_BUILD_DIR="$d/compiled"
mkdir "$FPLUS_BUILD_DIR"
uname -msr
if test -f /etc/alpine-release;then cat /etc/alpine-release;fi
zsh --version
gfortran --version |head -1
cd compiler/fxx
export FPP_FRONT_CHECKS=1
front=$(./fpp compiler-path)
test -x "$front"
cd "$root"
./fpp --version
./fpp check compiler/fxx/tests/v14/tensor_paths.fplus --deny-unsafe
if ./fpp check examples/interop/use_c.fplus --deny-unsafe >"$d/incorrect" 2>&1;then exit 1;fi
grep -q FPP1404 "$d/incorrect"
echo "PASS native boundary"
./fpp run compiler/fxx/tests/v14/fields.fplus --debug
./fpp run compiler/fxx/tests/v14/document.fplus --debug -- "$d/doc.json"
./fpp run compiler/fxx/tests/v14/axis.fplus --debug -- 9 7 -1
./fpp run compiler/fxx/tests/v14/lanes.fplus --debug -- 517
echo "PASS lane reduction"
echo "PASS Unicode, JSON, enumerate and axis reduction"
for name in control integers generic recursive unsigned tensors containers;do
  ./fpp build "compiler/fxx/tests/v14/$name.fplus" --debug -o "$d/$name"
  for i in 1 2 3 4 5 6 7 8 9 10;do "$d/$name" >"$d/out";done
  echo "PASS $name x10"
done
./fpp build compiler/fxx/tests/v14/tensor_paths.fplus --debug -o "$d/paths"
./fpp build compiler/fxx/tests/v14/science.fplus --science --debug -o "$d/science"
./fpp build compiler/fxx/tests/system/scoped.fplus --system --debug -o "$d/scoped"
gfortran -O2 -J "$d" -c examples/interop/native_tensor.f90 -o "$d/abi.o"
./fpp build examples/interop/use_tensor.fplus --debug --link "$d/abi.o" -o "$d/abi"
for n in 5 6 7 8 9 15 16 17 31 33;do
  "$d/paths" "$n" 9 >"$d/res"
  grep -q path-ok "$d/res"
  "$d/science" "$n" >"$d/res"
  grep -q science-ok "$d/res"
  "$d/scoped" "$n" >"$d/res"
  grep -q scoped-pass "$d/res"
  "$d/abi" "$n" 4 >"$d/res"
  grep -q tensors "$d/res"
done
echo "PASS native result, band, pivot, matrix and scoped memory x10"
cp -R examples/local_packages/app "$d/demo"
./fpp pack examples/local_packages/units --registry "$d/catalog"
./fpp pack examples/local_packages/geometry --registry "$d/catalog"
./fpp vendor "$d/demo" --registry "$d/catalog"
mv "$d/catalog" "$d/offline"
./fpp verify "$d/demo"
./fpp build "$d/demo/main.fplus" --locked --offline --incremental --jobs 2 --cache -o "$d/one"
./fpp build "$d/demo/main.fplus" --locked --offline --incremental --jobs 2 --cache --stats -o "$d/two" 2>"$d/stats"
grep -q "project cache hit" "$d/stats"
cmp "$d/one" "$d/two"
"$d/two"
echo "PASS local archive, lockfile, offline parallel build and verified project hit"
./fpp bootstrap
./fpp run compiler/fxx/tests/v14/science.fplus --science --cpu -- 33
./fpp run compiler/fxx/tests/v14/range64.fplus --debug -- 9007199254740993 9007199254741002 3 4 > "$d/range"
tr -d ' ' < "$d/range" > "$d/plain"
printf '%s\n' 9007199254740993 9007199254740996 9007199254740999 9007199254740999 3 > "$d/expected"
cmp "$d/plain" "$d/expected"
echo "PASS signed i64 range"
./fpp self verify
printf '1\n2\n3\n4\n5\n' > "$d/input.txt"
./fpp self run compiler/fxx/tools/bootstrap/summary.fplus -- "$d/input.txt" > "$d/out.txt"
grep -q sum=15 "$d/out.txt"
echo "PASS standalone compiler built statistics application"
/bin/sh compiler/fxx/tests/platform/host_cache.sh "$d/host-cache"
echo "PASS portable Linux"
