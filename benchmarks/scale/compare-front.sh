#!/bin/zsh -f
# Apply the historical linear lookup implementation to a private copy only.
emulate -LR zsh
setopt errexit nounset pipefail
[[ $# == 2 ]] || { print -ru2 'usage: compare-front.sh PROJECT NEW_RESULTS_DIR';exit 2; }
here=${0:A:h}
src="$here/../../compiler/fxx/src"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
for name in before after;do
  mkdir "$tmp/$name"
  cp -R "$src" "$tmp/$name/src"
  (
    cd "$tmp/$name/src"
    if [[ $name == before ]];then
      git apply --unidiff-zero --whitespace=error "$here/linear.patch"
    fi
    "${FC:-gfortran}" -O2 -ffp-contract=off -std=f2018 -J .. \
      tree.f90 parser.f90 lower.f90 llvm.f90 main.f90 -o ../fplus
  )
done
python3 "$here/front.py" "$1" "$tmp/before/fplus" "$tmp/after/fplus" "$2"
