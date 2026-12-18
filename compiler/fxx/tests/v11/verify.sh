#!/bin/zsh
set -eu
d=${1:A}
cd ${0:A:h:h:h}
mkdir -p build/v11
gfortran tests/v11/verify.f90 -o build/v11/verify
(cd "$d"; shasum -a 256 -c model.sha256 >/dev/null)
for i in {1..12};do
  build/v11/verify build/v11/input.f32 "$i"
  "$d/fxtri" build/v11/input.f32 build/v11/output.f32 1 >build/v11/probe.log
  grep -q 'bitwise PASS' build/v11/probe.log
  if ((i>=4 && i<=6));then grep -q 'CPU fallback' build/v11/probe.log;else grep -q 'requested rows' build/v11/probe.log;fi
  echo "probe $i PASS"
done
