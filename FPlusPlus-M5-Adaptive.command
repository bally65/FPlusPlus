#!/bin/zsh
set -eu
cd ${0:A:h}
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
./fpp --version
cd compiler/fxx
mkdir -p build/v12
d=$(mktemp -d "$PWD/build/v12/demo.XXXXXXXX")
print "F++ 1.4-dev demo: $d"
export OMP_WAIT_POLICY=PASSIVE
bench/v12/setup.sh "$d"
tests/v12/batch.sh "$d"
if [[ ${1:-} == --bench ]];then
  bench/v12/run.sh "$d" "$d/timing"
fi
print "Verified. Artifacts: $d"
