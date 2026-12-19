#!/bin/zsh -f
# Build the real compiler and host programs as x86-64 PE files.
emulate -LR zsh
setopt errexit pipefail nounset
[[ $# == 1 ]] || { print -ru2 'usage: native_windows.sh NEW_DIRECTORY';exit 2; }
out=${1:a}
mkdir "$out"
root=${0:A:h:h:h:h:h}
cd "$root"
fc=${FC_WINDOWS:-x86_64-w64-mingw32-gfortran}
"$fc" --version |head -1
[[ $("$fc" -dumpmachine) == x86_64-w64-mingw32* ]] || exit 2
w=$(mktemp -d)
trap 'rm -rf -- "$w"' EXIT
host="$out/F++ local"
mkdir "$host" "$host/runtime" "$host/stdlib" "$out/project" "$out/reference"
cp -p LICENSE THIRD_PARTY_NOTICES.md "$host/"
cp compiler/fxx/src/runtime/*.inc "$host/runtime/"
cp compiler/fxx/stdlib/*.fplus "$host/stdlib/"
flags=(-O2 -std=f2018 -fno-fast-math -ffp-contract=off -static -Wl,--stack,33554432 -J "$w")
"$fc" "$flags[@]" compiler/fxx/src/{tree,parser,lower,llvm,main}.f90 -o "$host/fplus.exe"
"$fc" "$flags[@]" compiler/fxx/tools/windows/native.f90 -o "$host/fpp.exe"
"$fc" "$flags[@]" compiler/fxx/src/packages/{digest,manifest,archive,resolve,cli}.f90 -o "$host/fpp-package.exe"
"$fc" "$flags[@]" compiler/fxx/tests/platform/compare.f90 -o "$out/reference/compare.exe"
. compiler/fxx/tests/platform/windows_samples.zsh
for app in "$apps[@]";do
  "$fc" "$flags[@]" "$out/reference/$app.f90" -o "$out/reference/$app.exe"
done
cp compiler/fxx/tests/platform/wine_host.sh "$out/"
cp compiler/fxx/tools/windows/README.md "$host/"
(
  cd "$out"
  file "F++ local/"*.exe reference/*.exe
  shasum -a 256 "F++ local/"*.exe reference/*.exe reference/*.f90 > PE.sha256
)
