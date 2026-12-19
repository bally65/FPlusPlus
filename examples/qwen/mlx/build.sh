#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h:h}
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
export SDKROOT=${SDKROOT:-$(xcrun --sdk macosx --show-sdk-path)}
# This path is embedded only in the local dylib. No Python in the decoder.
lib=${MLX_PATH:-$("${PYTHON:-python3}" -c 'from pathlib import Path; import mlx.core as mx; print(Path(mx.__file__).parent)')}
[[ -f "$lib/lib/libmlx.dylib" && -f "$lib/include/mlx/mlx.h" ]]
mkdir -p build/mlx
if [[ ${1:-} != --host-only ]]; then
  clang++ -std=c++20 -O3 -Wall -Wextra -isystem "$lib/include" -c mlx/ops.cpp -o build/mlx/ops.o
fi
gfortran -dynamiclib -fPIC -O3 -ffree-line-length-none -J build/mlx \
  -Wl,-install_name,@loader_path/libfpp_mlx.dylib -Wl,-rpath,"$lib/lib" \
  metal/metadata.f90 metal/tokenizer.f90 input.f90 mlx/host.f90 build/mlx/ops.o \
  -L"$lib/lib" -lmlx -lc++ -licucore -o build/libfpp_mlx.dylib
../../fpp build mlx/model.fplus --cpu --link "$PWD/build/libfpp_mlx.dylib" -o "$PWD/build/qwen-bf16"
echo 'Qwen3 BF16 executable ready in examples/qwen/build/qwen-bf16'
