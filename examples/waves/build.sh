#!/bin/zsh -f
# The WebAssembly backend builds the two kernels. F++ packages the page.
emulate -LR zsh
setopt errexit nounset pipefail
here=${0:A:h}
cli="$here/../../fpp"
build=(run "$here/embed.fplus" --std=m1 --cpu --deny-unsafe --cache)
if [[ ${1:-} == --self ]];then
  build=(self run "$here/embed.fplus")
  shift
fi
(( $#<=1 )) || { print -u2 'usage: build.sh [--self] [OUTPUT]';exit 2; }
out=${1:-$here/index.html}
out=${out:a}
[[ -d ${out:h} && ! -L $out && ( ! -e $out || -f $out ) ]] || exit 2
tmp=$(mktemp -d "${out:h}/.wave-build.XXXXXXXX")
pid=
trap 'if [[ -n $pid ]];then wait "$pid" || :;fi;rm -r -- "$tmp"' EXIT
"$cli" wasm "$here/step.fplus" --target wasm32 -o "$tmp/basic.wasm" &
pid=$!
"$cli" wasm "$here/step.fplus" --target wasm32-simd -o "$tmp/simd.wasm"
wait "$pid"
pid=
"$cli" "$build[@]" -- "$here" "$tmp/basic.wasm" "$tmp/simd.wasm" "$tmp/page" "${out:t}" > "$tmp/receipt"
mv -- "$tmp/page" "$out"
cat "$tmp/receipt"
