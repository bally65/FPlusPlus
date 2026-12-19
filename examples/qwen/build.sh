#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h}
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
export SDKROOT=${SDKROOT:-$(xcrun --sdk macosx --show-sdk-path)}
mkdir -p build
if [[ ${1:-} != --host-only ]]; then
  cp metal/qwen_kernels.f90 build/qwen_kernels.f90
  ../../compiler/fgpu "$PWD/build/qwen_kernels.f90"
fi
[[ -s build/qwen_kernels.metallib ]]
gfortran -dynamiclib -fPIC -O3 -ffree-line-length-none -J build \
  -Wl,-install_name,@loader_path/libfpp_qwen.dylib \
  metal/no_core.f90 ../../compiler/objc_rt.f90 metal/metadata.f90 \
  metal/tokenizer.f90 input.f90 metal/engine.f90 bridge.f90 \
  -licucore -framework Metal -framework Foundation -o build/libfpp_qwen.dylib
../../fpp build main.fplus --cpu --link "$PWD/build/libfpp_qwen.dylib" -o "$PWD/build/qwen"
echo 'Qwen3 executable ready in examples/qwen/build/qwen'
