#!/bin/zsh -f
# Invoked with discrete arguments by xargs, never with source text as code.
emulate -LR zsh
setopt errexit nounset pipefail
local fc=$1
shift
local part=$argv[-1] file
argv[-1]=()
case "$part" in
  main.o) file=main.f90;;
  part<->.o) file="main.f90.${part:r}.f90";;
  *) print -ru2 -- 'fpp: unexpected object identifier';exit 2;;
esac
exec "$fc" "$@" -J . -I . -c "$file" -o "$part"
