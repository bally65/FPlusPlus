# zsh. Reused by standalone CPU, C ABI objects and the CPU partition.
llvm_bin=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
llvm_lower() {
  flang -O3 -module-dir "${2:h}" -mcpu=native -fno-fast-math -ffp-contract=off -S -emit-llvm "$1" -o "$2"
}
llvm_optimize() {
  # Validate both boundaries of the O3 pipeline. Per-pass verification is
  # available for compiler debugging but scales poorly with thousands of loops.
  local passes='verify,default<O3>,verify'
  local -a diagnostics
  diagnostics=()
  case ${FPP_VERIFY_EACH:-0} in
    0) ;;
    1) diagnostics=(-verify-each);;
    *) print -ru2 'FPP_VERIFY_EACH requires 0 or 1';return 2;;
  esac
  "$llvm_bin/opt" -mtriple=arm64-apple-macosx27.2.0 -mcpu=native "-passes=$passes" \
    "${diagnostics[@]}" -S "$1" -o "$2"
}
llvm_object() {
  "$llvm_bin/llc" -O3 -mcpu=native -filetype=obj "$1" -o "$2"
}
