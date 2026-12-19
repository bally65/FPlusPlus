#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h}
backends=(debug cpu incremental lto)
if [[ ${1:-} == --m5 ]];then backends+=(llvm);fi
python3 packed_test.py "${backends[@]}"
python3 printing.py "${backends[@]}"
../../fpp run ../../../../examples/heterogeneous/check_policy.fplus --debug
python3 autodiff_test.py "${backends[@]}" portable
# Models, data, additional Python packages, network and device permissions are
# deliberately unnecessary for the compiler's default regression suite.
if [[ ${1:-} == --m5 ]];then
  tmp=$(mktemp -d)
  trap 'rm -rf -- "$tmp"' EXIT
  cp ../../../../examples/qwen/metal/qwen_kernels.f90 "$tmp/projection.f90"
  ../../../fgpu "$tmp/projection.f90"
  [[ -s "$tmp/projection.metallib" ]]
  print "PASS Qwen3 GPU library"
fi
