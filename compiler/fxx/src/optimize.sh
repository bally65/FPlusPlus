# zsh. Reused by standalone CPU, C ABI objects and the CPU partition.
llvm_bin=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
llvm_lower() {
  flang -O3 -mcpu=native -fno-fast-math -ffp-contract=off -S -emit-llvm "$1" -o "$2"
}
llvm_optimize() {
  "$llvm_bin/opt" -mtriple=arm64-apple-macosx27.2.0 -mcpu=native -passes='default<O3>' \
    -verify-each -S "$1" -o "$2"
}
llvm_object() {
  "$llvm_bin/llc" -O3 -mcpu=native -filetype=obj "$1" -o "$2"
}
