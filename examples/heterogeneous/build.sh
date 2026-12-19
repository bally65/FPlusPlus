#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h}
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
export SDKROOT=${SDKROOT:-$(xcrun --sdk macosx --show-sdk-path)}
d=${VISION_BUILD_DIR:-$PWD/build}
mkdir -p "$d/mod"
if [[ ${1:-} != --host-only ]];then
  cp kernels.f90 "$d/"
  ../../compiler/fgpu "$d/kernels.f90"
fi
clang -O2 -Wall -Wextra -c clock.c -o "$d/clock.o"
clang -O2 -Wall -Wextra -c ../vision/energy/counters.c -o "$d/counters.o"
gfortran -frecursive -fPIC -dynamiclib -O3 -ffp-contract=off -fno-fast-math -I../../compiler/fxx/src/auto -J "$d/mod" \
    -Wl,-install_name,@loader_path/libvision.dylib ../../compiler/objc_rt.f90 native.f90 plans.f90 \
    "$d/counters.o" "$d/clock.o" -framework Accelerate -framework Metal -framework CoreML \
    -framework Foundation -o "$d/libvision.dylib"
../../fpp build classify.fplus --system --cpu --link "$d/libvision.dylib" -o "$d/classify"
clang -O2 -Wall -Wextra -dynamiclib telemetry.c -framework IOKit -framework CoreFoundation \
  -Wl,-install_name,@loader_path/libtelemetry.dylib -o "$d/libtelemetry.dylib"
../../fpp build power.fplus --system --cpu --link "$d/libvision.dylib" --link "$d/libtelemetry.dylib" -o "$d/power"
echo "Ready in $d/classify and $d/power"
