#!/bin/zsh -f
# Cross-compile the F++ CPU toolchain as ARM64 PE files using Flang and LLD.
emulate -LR zsh
setopt errexit pipefail nounset
[[ $# == 1 ]] || { print -ru2 'usage: native_arm64.sh NEW_DIRECTORY';exit 2; }
out=${1:a}
: ${WIN_ARM_SYSROOT:?Set WIN_ARM_SYSROOT to an unpacked MSYS2 clangarm64 prefix}
rt="${WIN_ARM_SYSROOT:a}/lib"
compiler=${WIN_ARM_FC:-flang}
linker=${WIN_ARM_LLD:-lld}
runtime_lib=${WIN_ARM_BUILTINS:-"$rt/clang/23/lib/windows/libclang_rt.builtins-aarch64.a"}
for f in "$rt/crt2.o" "$rt/libflang_rt.runtime.a" "$runtime_lib";do
  [[ -f $f ]] || { print -ru2 -- "Missing $f";exit 2; }
done
"$compiler" --version |head -1
mkdir "$out"
root=${0:A:h:h:h:h:h}
cd "$root"
w=$(mktemp -d)
trap 'rm -rf -- "$w"' EXIT
host="$out/F++ local"
mkdir "$host" "$host/runtime" "$host/stdlib" "$out/project" "$out/reference"
cp -p LICENSE THIRD_PARTY_NOTICES.md "$host/"
cp compiler/fxx/src/runtime/*.inc "$host/runtime/"
cp compiler/fxx/stdlib/*.fplus "$host/stdlib/"
link_windows() {
  local file_out=$1;shift
  "$linker" -flavor gnu -m arm64pe --subsystem console --stack 33554432 -Bstatic -L"$rt" \
    -o "$file_out" "$rt/crt2.o" "$@" "$rt/libflang_rt.runtime.a" \
    -lc++ -lc++abi -lunwind -lmingw32 -lmingwex -lucrt "$runtime_lib" \
    -lwinpthread -lkernel32 -ladvapi32 -lshell32 -luser32
}
src="$root/compiler/fxx/src"
flags=(-target aarch64-w64-windows-gnu -fno-fast-math -ffp-contract=off -module-dir "$w" -I"$src")
objects=()
for part in tree parser lower llvm main;do
  "$compiler" "$flags[@]" -O1 -c "$src/$part.f90" -o "$w/$part.o"
  objects+=("$w/$part.o")
done
link_windows "$host/fplus.exe" "$objects[@]"
"$compiler" "$flags[@]" -O1 -c compiler/fxx/tools/windows/native.f90 -o "$w/launcher.o"
link_windows "$host/fpp.exe" "$w/launcher.o"
"$compiler" "$flags[@]" -O2 -c compiler/fxx/tests/platform/compare.f90 -o "$w/compare.o"
link_windows "$out/reference/compare.exe" "$w/compare.o"
. compiler/fxx/tests/platform/windows_samples.zsh
for app in "$apps[@]";do
  "$compiler" "$flags[@]" -O2 -c "$out/reference/$app.f90" -o "$w/ref-$app.o"
  link_windows "$out/reference/$app.exe" "$w/ref-$app.o"
done
cp compiler/fxx/tests/platform/wine_host.sh "$out/"
cp compiler/fxx/tools/windows/README.md "$host/"
(
  cd "$out"
  file "F++ local/"*.exe reference/*.exe
  shasum -a 256 "F++ local/"*.exe reference/*.exe reference/*.f90 > PE.sha256
)
