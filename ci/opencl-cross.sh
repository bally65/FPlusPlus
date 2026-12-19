#!/bin/bash
# Device compilation only. This job never claims a physical GPU was used.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export FPLUS_BUILD_DIR="$work/cache"
dpkg-query -W intel-ocloc libigdfcl1 libigc1 clang-17 lld-17 llvm-17 rocm-device-libs-17
bc=$(dpkg-query -L rocm-device-libs-17 | grep '/opencl.bc$' | head -1)
test -f "$bc"
lib=$(dirname "$bc")
echo "OpenCL bitcode $bc"
for layer in 1 2 3; do
  ./fpp opencl "examples/cuda/vision/layer$layer.fplus" --deny-unsafe -o "$work/layer$layer.cl"
done
cd "$work"
for layer in 1 2 3; do
  file=layer$layer.cl
  sha256sum "$file"
  mkdir "intel$layer"
  ocloc compile -file "$file" -device dg2 -options "-cl-std=CL1.2" -out_dir "intel$layer" -output "layer$layer"
  intel=$(find "intel$layer" -type f -name '*.bin' -print -quit)
  test -s "$intel"
  echo "PASS Intel DG2 offline $layer $(sha256sum "$intel" |cut -d' ' -f1) $(wc -c < "$intel")"
  clang-17 -O2 -Werror -x cl -cl-std=CL1.2 -ffp-contract=off -target amdgcn-amd-amdhsa \
    --rocm-device-lib-path="$lib" -mcpu=gfx1100 -c "$file" -o "amd$layer.o"
  ld.lld-17 -shared --no-undefined "amd$layer.o" -o "amd$layer.hsaco"
  llvm-readobj-17 -h "amd$layer.hsaco" > meta
  grep -q 'EM_AMDGPU' meta
  grep -q 'GFX1100' meta
  llvm-nm-17 "amd$layer.hsaco" > symbols
  grep -q ' T fplus$' symbols
  if grep -Eq ' U ' symbols; then cat symbols;exit 1;fi
  echo "PASS AMD gfx1100 offline $layer $(sha256sum "amd$layer.hsaco"|cut -d' ' -f1) $(wc -c < "amd$layer.hsaco")"
done
