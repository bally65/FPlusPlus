# Freestanding, fixed-shape direct IR kernels. A target must be explicit.
fpp_cross_object() {
  local triple cpu=generic
  local -a codegen
  codegen=()
  case "$cross" in
    macos-arm64) triple=arm64-apple-macosx13.0.0;cpu=apple-m1;;
    macos-x86_64) triple=x86_64-apple-macosx13.0.0;cpu=x86-64;;
    ios-arm64) triple=arm64-apple-ios16.0.0;cpu=apple-a14;;
    ios-simulator-arm64) triple=arm64-apple-ios16.0.0-simulator;cpu=apple-m1;;
    linux-arm64) triple=aarch64-unknown-linux-gnu;;
    linux-x86_64) triple=x86_64-unknown-linux-gnu;cpu=x86-64;;
    windows-arm64) triple=aarch64-pc-windows-msvc;;
    windows-x86_64) triple=x86_64-pc-windows-msvc;cpu=x86-64;;
    cortex-m4) triple=thumbv7em-none-eabihf;cpu=cortex-m4;codegen=(-mattr=+vfp4d16sp -float-abi=hard);;
    wasm32) triple=wasm32-unknown-unknown;;
    wasm32-simd) triple=wasm32-unknown-unknown;codegen=(-mattr=+simd128);;
    *) print -ru2 -- "unsupported direct kernel target: $cross"; return 2;;
  esac
  "$llvm_bin/opt" -mtriple="$triple" -mcpu="$cpu" '-passes=verify,default<O3>,verify' -S "$host" -o "$tmp/cross.ll"
  "$llvm_bin/llc" -O3 -mtriple="$triple" -mcpu="$cpu" "$codegen[@]" -filetype=obj "$tmp/cross.ll" -o "$tmp/cross.o"
}
fpp_wasm() {
  local -a wasm_link
  local rust_host linker
  if [[ -n ${WASM_LD:-} ]];then
    wasm_link=("$WASM_LD")
  elif command -v wasm-ld >/dev/null;then
    wasm_link=(wasm-ld)
  elif [[ -x "$llvm_bin/wasm-ld" ]];then
    wasm_link=("$llvm_bin/wasm-ld")
  elif command -v rustc >/dev/null;then
    rust_host=$(rustc -vV | awk '/^host:/ {print $2}')
    linker="$(rustc --print sysroot)/lib/rustlib/$rust_host/bin/rust-lld"
    [[ -x $linker ]] || { print -u2 'WASM_LD must point to wasm-ld'; return 2; }
    wasm_link=("$linker" -flavor wasm)
  else
    print -u2 'set WASM_LD to the path of wasm-ld';return 2
  fi
  "$wasm_link[@]" --no-entry --export=fplus --export-memory --export=__heap_base --strip-all \
    --initial-memory=262144 --max-memory=268435456 "$tmp/cross.o" -o "$tmp/module.wasm"
}
