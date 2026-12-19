#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd "${0:A:h:h:h}"
(( $#==0 )) || [[ $# == 1 && $1 == --check ]] || { print -u2 'usage: build.sh [--check]';exit 2; }
[[ -d docs && ! -L docs && ! -L docs/checklist.html ]] || exit 2
tmp=$(mktemp -d "$PWD/docs/.checklist.XXXXXXXX")
trap 'rm -r -- "$tmp"' EXIT
./fpp run tools/report/build.fplus --std=m1 --cpu --cache --deny-unsafe -- "$tmp/page" "$tmp/links" >"$tmp/summary"
while IFS= read -r f;do
  [[ -f $f && ${f:A} == "$PWD/"* ]] || { print -u2 "Invalid evidence link $f";exit 1; }
done < "$tmp/links"
if (( $# ));then
  cmp "$tmp/page" docs/checklist.html
else
  [[ -f docs/checklist.html || ! -e docs/checklist.html ]] || exit 2
  mv -- "$tmp/page" docs/checklist.html
fi
cat "$tmp/summary"
