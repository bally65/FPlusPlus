#!/bin/zsh -f
# Test upgrades using two trusted local source trees in a temporary prefix.
emulate -LR zsh
setopt errexit nounset pipefail
if [[ $# != 2 || ( "$2" != standard && "$2" != shared ) ]];then
  print -ru2 'usage: upgrade.sh ORIGINAL_1_3_ROOT standard|shared'
  exit 2
fi
before=${1:A}
now=${0:A:h:h:h:h:h}
[[ -x "$before/install.sh" && -x "$before/fpp" && -x "$now/fpp" ]] || exit 2
[[ "$("$before/fpp" --version)" == 'F++ 1.3.0 '* ]] || { print -ru2 'expected F++ 1.3.0';exit 2; }
d=$(mktemp -d "${TMPDIR:-/tmp}/Fpp upgrade.XXXXXXXX")
d=${d:A}
trap 'rm -rf -- "$d"' EXIT
export XDG_CACHE_HOME="$d/cache"
unset FPLUS_BUILD_DIR FPLUS_MODULE_DIR FPLUS_PACKAGE_DIR FPLUS_LSP_OVERLAY FPLUS_CELL
if [[ $2 == shared ]];then export FPLUS_BUILD_DIR="$d/共用 cache";fi
prefix="$d/測試 安裝"
mkdir "$prefix"
print -r -- keep > "$prefix/使用者資料"
app="$prefix/bin/fpp"
"$before/install.sh" --prefix "$prefix" > "$d/install.log"
"$app" --version
"$app" init "$d/練習" > "$d/created"
(cd "$d/練習"; "$app" test; "$app" run -- 7 > "$d/old.txt")
if [[ $2 == shared ]];then
  cp "$FPLUS_BUILD_DIR/fplus" "$d/original"
fi
"$now/install.sh" --upgrade --prefix "$prefix" > "$d/upgrade.log"
"$app" --version
(cd "$d/練習"; "$app" test; "$app" run -- 7 > "$d/new.txt")
cmp "$d/old.txt" "$d/new.txt"
print 'PASS same project output before and after upgrade'
"$app" run "$now/examples/observations.fplus" --cpu --deny-unsafe -- "$now/examples/observations.json" > "$d/output.txt"
"$app" run "$now/compiler/fxx/tests/platform/inspect_observations.fplus" --cpu --deny-unsafe -- "$d/output.txt"
"$app" self verify
if [[ $2 == shared ]];then
  cmp "$FPLUS_BUILD_DIR/fplus" "$d/original"
  [[ "$("$app" compiler-path)" == "$FPLUS_BUILD_DIR/tools-v2/"*/fplus ]]
  print 'PASS shared cache preserved original 1.3 compiler bytes'
fi
backup=("$prefix"/lib/.fpp-backup.*/fplusplus)
[[ $#backup == 1 ]]
"$backup[1]/fpp" --version |grep -F '1.3.0'
print own > "$prefix/lib/fplusplus/user-created.txt"
if "$now/uninstall.sh" --prefix "$prefix" > "$d/refusal.log" 2>&1;then exit 1;fi
grep -q own "$prefix/lib/fplusplus/user-created.txt"
mv "$prefix/lib/fplusplus/user-created.txt" "$d"
print 'PASS uninstall refused a modified installation'
"$now/uninstall.sh" --prefix "$prefix" > "$d/removed.log"
[[ ! -e "$app" && ! -e "$prefix/lib/fplusplus" ]]
[[ -f "$prefix/使用者資料" && -d "$backup[1]" ]]
"$backup[1]/fpp" run "$d/練習/main.fplus" -- 7 > "$d/restored.txt"
cmp "$d/restored.txt" "$d/old.txt"
print 'PASS backup still runs, application and user files preserved'
