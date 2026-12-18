#!/bin/zsh
set -eu
cd ${0:A:h:h:h}
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
if ! "${CORE_PY:-python3}" -c 'import coremltools,numpy' >/dev/null 2>&1; then
  echo 'Set CORE_PY to a Python environment with coremltools 9 and numpy for the offline Core ML export.' >&2
  exit 1
fi
mkdir -p build/v11
d=$(mktemp -d "$PWD/build/v11/demo.XXXXXXXX")
print "F++ test directory $d"
gfortran -O2 bench/v11/make.f90 -o "$d/make"
"$d/make" "$d/m5" <<< '1024 1024 1024'
./fpp hybrid samples/dense1024.fplus --weights "$d/m5.weights" -o "$d/model"
(cd "$d/model"; shasum -a 256 -c model.sha256 >/dev/null)
"$d/model/fxtri" "$d/m5.input" "$d/result.bin" 10
if [[ ${1:-} == --bench ]];then
  for r in 1 2 3;do
    bench/v11/dense.sh "$d/model" "$d/m5.input" 42 >"$d/dense$r.csv"
  done
  print "Timing CSV files are in $d"
fi
