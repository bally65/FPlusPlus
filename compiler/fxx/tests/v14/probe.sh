#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
here=${0:A:h}
compiler=${1:-$here/../../fpp}
compiler=${compiler:A}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
print 'backend,trial,inside,outside,absolute_difference'
for mode in cpu llvm;do
  "$compiler" build "$here/precision_probe.fplus" --"$mode" -o "$tmp/probe"
  for i in {1..10};do
    "$tmp/probe" | awk -v mode="$mode" -v i="$i" '
      $1=="inside"{a=$2}
      $1=="outside"{b=$2}
      $1=="difference"{d=$2}
      END{if(a==""||b==""||d=="") exit 1;print mode "," i "," a "," b "," d}'
  done
done
