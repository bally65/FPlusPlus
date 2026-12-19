#!/bin/zsh -f
# Count every tracked byte in the original compiler scope, including launchers.
emulate -LR zsh
setopt errexit nounset pipefail
cd "${0:A:h:h:h}"
cmd=(run tools/report/core.fplus --std=m1 --deny-unsafe --cpu --cache)
if [[ ${1:-} == --self ]];then
  cmd=(self run tools/report/core.fplus)
  shift
fi
(( $#<=1 )) || { print -u2 'usage: core.sh [--self] [REVISION]';exit 2; }
revision=$(git rev-parse --verify --end-of-options "${1:-HEAD}^{commit}")
list=$(mktemp "${TMPDIR:-/tmp}/fpp-core.XXXXXXXX")
trap 'rm -- "$list"' EXIT
git ls-tree -rz --format='%(objectsize)%x09%(path)' "$revision" -- compiler/fxx/fxx.f90 compiler/fxx/src > "$list"
./fpp "$cmd[@]" -- "$list"
