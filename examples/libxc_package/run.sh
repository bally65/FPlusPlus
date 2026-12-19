#!/bin/zsh -f
# Re-create a project from an existing local registry. Never write to it.
emulate -LR zsh
setopt errexit nounset pipefail
[[ $# == 1 && -x $1 && ! -d $1 ]] || { print -ru2 'run.sh /path/to/FPlusPlus/fpp';exit 2; }
compiler=${1:A}
root=${0:A:h}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export FPLUS_BUILD_DIR=${FPLUS_BUILD_DIR:-"$tmp/cache"}
export FPP_MAX_NODES=10000000 FPP_MAX_STEPS=8000000 FPP_MAX_MODULES=1024
unset FPLUS_MODULE_DIR FPLUS_PACKAGE_DIR FPLUS_LSP_OVERLAY
cp -R "$root/app" "$tmp/project"
"$compiler" vendor "$tmp/project" --registry "$root/registry"
"$compiler" verify "$tmp/project"
"$compiler" build "$tmp/project/main.fplus" --locked --offline --incremental --jobs 4 --cache -o "$tmp/evaluate"
"$tmp/evaluate" "$root/demo/test101.csv" > "$tmp/actual.txt"
cmp "$tmp/actual.txt" "$root/demo/expected.txt"
print 'PASS registry install, two package locks, 2,115 helpers and 28,444 exact FP64 outputs'
