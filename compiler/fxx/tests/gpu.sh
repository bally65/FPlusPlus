#!/bin/zsh
set -eu
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
cd ${0:A:h:h}
if [[ -z ${METAL_BIN:-} ]] && ! xcrun metal --version >/dev/null 2>&1; then
  bins=(/var/run/com.apple.security.cryptexd/mnt/*Metal*/Metal.xctoolchain/usr/bin(N))
  (( ${#bins} == 1 )) || { echo 'set METAL_BIN to the Metal toolchain bin directory'; exit 1; }
  export METAL_BIN=$bins[1] SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
fi
mkdir -p build
cp examples/saxpy.fxx build/axpy.fxx
../fgpu build/axpy.fxx
gfortran -O2 -J build ../objc_rt.f90 ../tests/run_saxpy.f90 -framework Metal -framework Foundation -o build/run_saxpy
for w in 1 4 8; do
  echo "saxpy_w$w"
  build/run_saxpy build/axpy.metallib saxpy_w$w $w
done
