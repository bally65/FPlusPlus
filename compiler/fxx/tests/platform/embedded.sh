#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h}
f=../../../../fpp
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
"$f" object embedded.fplus --target cortex-m4 -o "$d/expr.o"
clang_llvm=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
"$clang_llvm/clang" -O2 -ffreestanding -fno-builtin -ffp-contract=off --target=armv7em-none-eabihf \
  -mcpu=cortex-m4 -mfloat-abi=hard -mfpu=fpv4-sp-d16 -c embedded.c -o "$d/start.o"
if command -v ld.lld >/dev/null;then
  linker=(ld.lld)
else
  host=$(rustc -vV|awk '/^host:/{print $2}')
  linker=("$(rustc --print sysroot)/lib/rustlib/$host/bin/rust-lld" -flavor gnu)
fi
"$linker[@]" --entry=0 -T board.ld "$d/start.o" "$d/expr.o" -o "$d/check.elf"
"$clang_llvm/llvm-size" "$d/check.elf"
"${QEMU_ARM:-qemu-system-arm}" -M mps2-an386 -display none -serial none -monitor none -nic none \
  -no-reboot -semihosting-config enable=on,target=native -kernel "$d/check.elf"
