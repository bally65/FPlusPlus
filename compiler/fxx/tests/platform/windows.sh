#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
out=${1:a}
mkdir "$out"
cd ${0:A:h}
f=../../../../fpp
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
llvm=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
if command -v lld-link >/dev/null;then linker=(lld-link)
else
  rust_host=$(rustc -vV |awk '/^host:/{print $2}')
  linker=("$(rustc --print sysroot)/lib/rustlib/$rust_host/bin/rust-lld" -flavor link)
fi
for arch in arm64 x86_64;do
  triple=x86_64-pc-windows-msvc
  if [[ $arch == arm64 ]];then triple=aarch64-pc-windows-msvc;fi
  "$f" object ../../../../examples/waves/step.fplus --target windows-$arch -o "$d/step.o"
  for name in valid control;do
    flags=()
    if [[ $name == control ]];then flags=(-DCONTROL);fi
    "$llvm/clang" -target "$triple" -O3 -ffreestanding -ffp-contract=off "$flags[@]" -c pe_check.c -o "$d/check.o"
    "$linker[@]" /nodefaultlib /subsystem:console /entry:run /dynamicbase /nxcompat "/out:$out/$arch-$name.exe" "$d/check.o" "$d/step.o"
    file "$out/$arch-$name.exe"
  done
done
