#!/bin/sh
# This test receives a previously unused directory from a disposable CI run.
set -eu
cd "$(dirname "$0")/../../../.."
case $# in 1) ;; *) exit 2;; esac
d="$1"
mkdir "$d"
d=$(cd "$d" && pwd)
: "${FPLUS_BUILD_DIR:?isolated build directory required}"
front=$(./fpp compiler-path)
test -s "$front"
test -s "$front.sha256"
case "$front" in */tools-v2/*/fplus) ;; *) exit 1;; esac
old="$FPLUS_BUILD_DIR/fplus"
test ! -e "$old"
test ! -L "$old"
printf '%s\n' '#!/bin/sh' 'exit 93' > "$old"
chmod 700 "$old"
cat >"$d/entry.fplus" <<'SRC'
from item import update
print(update(i64(7)))
SRC
cat >"$d/item.fplus" <<'SRC'
def update(n: i64) -> i64:
    return n+1
SRC
for mode in miss hit;do
  ./fpp check "$d/entry.fplus" --cache --deny-unsafe --stats > "$d/check" 2>"$d/log"
  grep -q "syntax $mode" "$d/log"
  grep -qx 'OK' "$d/check"
done
FPP_BATCH_UNITS=0 ./fpp build "$d/entry.fplus" --incremental --stats -o "$d/single" 2> "$d/first.log"
FPP_BATCH_UNITS=1 ./fpp build "$d/entry.fplus" --incremental --stats -o "$d/group" 2> "$d/second.log"
grep -q 'indexed=1 restored=1' "$d/second.log"
grep -q 'compiled=0 reused=3' "$d/second.log"
cmp "$d/single" "$d/group"
test "$("$d/group"|tr -d ' ')" = 8
grep -qx 'exit 93' "$old"
echo "PASS verified tool directory, legacy file preserved, syntax miss and hit, scalar-to-batch reuse"
