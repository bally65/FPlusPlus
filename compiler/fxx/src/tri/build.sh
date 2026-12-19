#!/bin/zsh
set -eu
set -o pipefail
here=${0:A:h:h:h}
exe=$1; src=$2; weights=$3; dest=$4; d=$5/bundle
source "$here/src/optimize.sh"
mode=${6:-hybrid}
split=split; module=tri; program=fxtri; cpu=cpu; full=full
if [[ $mode == adaptive ]];then
  split=adaptive; module=auto; program=fxauto; cpu=part; full=all
fi
mkdir "$d"
cp "$weights" "$d/weights.bin"
"$exe" "$src" "$split" "$d/cpu.f90" "$d/device"
"$exe" "$src" kernel "$d/all.f90" "$d/device"
if [[ $mode == adaptive ]];then
  gfortran -O2 "$here/src/auto/shape.f90" -o "$d/shape"
  "$d/shape" "$d/device.shape" "$d/weights.bin"
fi
read -r m k n nc ng na < "$d/device.shape"
print "integer,parameter::m=$m,k=$k,n=$n,nc=$nc,ng=$ng,na=$na" > "$d/config.inc"
if [[ $mode == adaptive ]];then
  print "Adaptive FP32 $m x $k x $n; CPU tile $nc / Core ML block $na"
else
  print "CPU $nc / Metal $ng / Core ML $na rows. K=$k N=$n"
fi
# Do not leak a Metal-specific SDKROOT into the compiler cache identity.
# Both builds use a single private copy of the model and independent outputs.
(
  set -eu
  package="$d/fxproj.mlpackage"
  mkdir -p "$package/Data/com.apple.CoreML/weights"
  cp "$here/src/tri/Manifest.json" "$package/"
  # Generate the exact projection from the same private weight snapshot the
  # executable will read. The exporter is a checked, ordinary F++ program.
  "$here/fpp" run "$here/src/tri/pack.fplus" --std=m1 --cpu --deny-unsafe --cache -- \
    "$d/device.shape" "$d/weights.bin" "$package" "$mode"
  xcrun coremlcompiler compile "$d/fxproj.mlpackage" "$d"
  xcrun clang -fobjc-arc -Os "$here/src/tri/plan.m" -framework Foundation -framework CoreML -o "$d/inspect-plan"
  plan_args=("$d/fxproj.mlmodelc")
  if [[ $mode == adaptive ]];then plan_args+=("$d/placement.txt");fi
  "$d/inspect-plan" "$plan_args[@]"
  rm -- "$d/inspect-plan"
) &
pack_pid=$!
trap 'if [[ -n $pack_pid ]];then wait "$pack_pid" || :;fi' EXIT
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
for key in cpu all;do
  if [[ $key == cpu ]];then id=$cpu;else id=$full;fi
  sed -i '' "s/subroutine fplus(/subroutine fpp_${id}(/" "$d/$key.f90"
  llvm_lower "$d/$key.f90" "$d/$key.raw.ll"
  llvm_optimize "$d/$key.raw.ll" "$d/$key.ll"
  llvm_object "$d/$key.ll" "$d/$id.o"
done
if [[ -z ${METAL_BIN:-} ]] && ! xcrun metal --version >/dev/null 2>&1; then
  bins=(/var/run/com.apple.security.cryptexd/mnt/*Metal*/Metal.xctoolchain/usr/bin(N))
  (( ${#bins}==1 )) || { print -u2 'Metal toolchain not found'; exit 1; }
  export METAL_BIN=$bins[1] SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
fi
if [[ $mode == adaptive ]];then
  gfortran "$here/src/auto/tile.f90" -o "$d/tile"
  "$d/tile" > "$d/gpu.f90"
  FGPU_STRICT=1 "$here/../fgpu" "$d/gpu.f90"
  if grep -Eq 'fmuladd|llvm.fma|f(add|mul) (fast|contract|reassoc)' "$d/gpu.air.ll";then
    print -u2 'non-strict GPU IR';exit 1
  fi
else
  sed -n '/^subroutine k_nax4(/,/^end subroutine/p' "$here/../tests/kernels/nax.f90" > "$d/gpu.f90"
  "$here/../fgpu" "$d/gpu.f90"
fi
flags=(-O3 -mcpu=native -fno-fast-math -ffp-contract=off -J "$d" -fopenmp)
for mod in "$here/../objc_rt" "$here/src/tri/devices" "$here/src/$module/engine";do
  gfortran "$flags[@]" -c "$mod.f90" -o "$d/${mod:t}.o"
done
gfortran "$flags[@]" "$here/src/$module/run.f90" "$d/$cpu.o" "$d/$full.o" "$d"/{engine,devices,objc_rt}.o \
  -framework Foundation -framework Metal -Wl,-needed_framework,CoreML -o "$d/$program"
rc=0
wait "$pack_pid" || rc=$?
pack_pid=
(( !rc )) || exit $rc
(cd "$d";shasum -a 256 weights.bin gpu.metallib fxproj.mlmodelc/**/*(.D) > model.sha256)
[[ ! -e $dest && ! -L $dest ]] || { print -u2 'bundle already exists';exit 2; }
mv "$d" "$dest"
