#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h}
out=$(mktemp -d)
trap 'rm -rf -- "$out"' EXIT
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
if [[ ${1:-} != --driver-only ]];then
  python3 verify.py
  python3 vision.py
  python3 -B kit.py
fi
demo=../../../../examples/cuda
cmp map.fplus "$demo/map.fplus"
clang -O2 -Wall -Wextra -Werror -std=c11 -ffp-contract=off -c stub.c -o "$out/mock.o"
gfortran -O2 -std=f2018 -ffp-contract=off -fcheck=all -J "$out" "$demo/driver.f90" \
   "$demo/run.f90" "$out/mock.o" -o "$out/host"
unset FPP_MOCK_DRIVER_FAULT
"$out/host" map.ptx
for stage in {1..20};do
  if FPP_MOCK_DRIVER_FAULT=$stage "$out/host" map.ptx >"$out/result" 2>&1;then exit 1;fi
  grep -qx "Driver status $((900+stage))" "$out/result"
  if grep -Eqi 'assertion failed|SIGABRT|SIGSEGV' "$out/result";then cat "$out/result";exit 1;fi
done
echo 'PASS CUDA host ABI mock, error codes and release order at 20 fault points'
