#!/bin/zsh
set -eu
dest=${1:A}
cd ${0:A:h:h:h}
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-27.2}
mkdir -p "$dest"
gfortran -O2 bench/v12/data.f90 -o "$dest/make"
for key in dense1024 square512 rect768 grid;do
  kind=0;src=$key
  case $key in
    dense1024) dims='1024 1024 1024';;
    square512) dims='512 512 512';;
    rect768) dims='768 512 1024';;
    grid) dims='1024 512 2048';src=grid;kind=1;;
  esac
  "$dest/make" "$dest/$key" <<< "$dims 27911 $kind"
  ./fpp adaptive "samples/$src.fplus" --weights "$dest/$key.w" -o "$dest/$key"
  (cd "$dest/$key";shasum -a 256 -c model.sha256 >/dev/null)
  "$dest/$key/fxauto" "$dest/$key.x" "$dest/$key.answer" 3
  "$dest/$key/fxauto" "$dest/$key.x" "$dest/$key.three" 1 triple
  cmp "$dest/$key.answer" "$dest/$key.three"
done
