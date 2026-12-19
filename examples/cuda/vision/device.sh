#!/bin/zsh -f
# Native Linux only. Never link the host driver fixture here.
emulate -LR zsh
setopt errexit nounset pipefail
[[ $# == 1 || $# == 3 ]] || { print -ru2 'device.sh NEW_DIRECTORY [MODEL_DIRECTORY DATA_DIRECTORY]';exit 2; }
out=${1:a}
shift
d=${0:A:h}
root=${d:h:h:h}
sm=${FPP_CUDA_SM:-sm_80}
case "$sm" in
  sm_70|sm_75|sm_80|sm_86|sm_89|sm_90|sm_100|sm_120) ;;
  *) print -ru2 'unknown target';exit 2;;
esac
mkdir "$out"
for name in layer1 layer2 layer3;do
  "$root/fpp" ptx "$d/$name.fplus" --target "$sm" -o "$out/$name.ptx"
done
if command -v nvidia-smi >/dev/null;then
  nvidia-smi --query-gpu=name,driver_version --format=csv,noheader > "$out/devices.csv"
fi
compiler=${FC:-gfortran}
"$compiler" -O3 -std=f2018 -ffp-contract=off -fno-fast-math -J "$out" \
  "$d/../driver.f90" "$d/compare.F90" -lcuda -o "$out/check"
for trial in {0..9};do
  FPP_CUDA_ROTATION=$trial "$out/check" "$out" "$@" > "$out/run-$trial.log"
  grep -qx 'BACKEND CUDA Driver API' "$out/run-$trial.log"
  grep -q '^TOTAL ' "$out/run-$trial.log"
  grep '^TOTAL ' "$out/run-$trial.log"
  grep '^CLASSES ' "$out/run-$trial.log" > "$out/labels-$trial.txt"
  if (( trial ));then cmp "$out/labels-0.txt" "$out/labels-$trial.txt";fi
done
print 'PASS ten native Driver API runs with exact FP32 comparisons and stable classes'
