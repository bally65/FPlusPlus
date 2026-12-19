#!/bin/zsh -f
# Run from any directory. All installed files live in a fresh private test tree.
emulate -LR zsh
setopt errexit nounset pipefail
top=${0:A:h:h:h:h:h:h}
stage=${1:-"$top/compiler/fxx/build/cli"}
mkdir -p "$stage"
tmp=$(mktemp -d "${stage:A}/fpp.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
fpp="$top/fpp"
prefix="$tmp/with spaces"
project="$tmp/專案 01"
exe="$prefix/bin/fpp"

expect_error() {
  if "$@" >"$tmp/rejected" 2>&1; then
    print -ru2 -- "unexpected success: $*"
    exit 1
  fi
}
expect_value() {
  local want=$1
  shift
  "$@" >"$tmp/value"
  awk -v want="$want" '{for(i=1;i<=NF;i++){n++;v=$i}} END{exit !(n==1 && v+0==want+0)}' "$tmp/value" ||
    { print -ru2 -- "expected $want"; cat "$tmp/value"; exit 1; }
}

"$fpp" help | grep 'fpp init' >/dev/null
"$fpp" --version | grep -F '1.4.0-dev' >/dev/null
expect_error "$top/install.sh"
expect_error "$top/install.sh" --prefix ''
expect_error "$top/uninstall.sh" --prefix "$tmp/absent"
expect_error env FC="$tmp/no-compiler" "$fpp" doctor
mkdir -p "$prefix/bin" "$prefix/lib"
echo sentinel >"$prefix/bin/fpp"
expect_error "$top/install.sh" --prefix "$prefix"
grep -q sentinel "$prefix/bin/fpp"
mv "$prefix/bin/fpp" "$prefix/bin/preserve"
mkdir -p "$tmp/target" "$tmp/redirect"
ln -s "$tmp/target" "$tmp/redirect/bin"
expect_error "$top/install.sh" --prefix "$tmp/redirect"
[[ ! -e "$tmp/target/fpp" ]]
"$top/install.sh" --prefix "$prefix"
expect_error "$top/install.sh" --prefix "$prefix"
"$exe" doctor
export PATH="$prefix/bin:$PATH"
[[ $(command -v fpp) == "$exe" ]]
print 'PASS prefix isolation and doctor'

mkdir "$tmp/existing"
echo sentinel >"$tmp/existing/mathlib.fplus"
expect_error "$exe" init "$tmp/existing"
grep -q sentinel "$tmp/existing/mathlib.fplus"
[[ ! -f "$tmp/existing/main.fplus" ]]
expect_error "$exe" test "$tmp/existing"
"$exe" init "$project"
expect_error "$exe" init "$project"
cd "$project"
"$exe" check
expect_value 9 fpp run
expect_value 25 "$exe" run -- 5
expect_value 6.25 "$exe" main.fplus -- -2.5
"$exe" build
expect_value 16 ./build/main 4
"$exe" build --cpu -o "$tmp/custom app"
expect_value 36 "$tmp/custom app" 6
"$exe" test
print 'PASS init, sibling import, project defaults, arguments and native binary'

mkdir -p tests/nested
echo 'assert 2 + 2 == 4' >tests/nested/valid_test.fplus
echo 'assert 2 + 2 == 5' >tests/test_wrong.fplus
expect_error "$exe" test
grep -Fq 'FAIL tests/test_wrong.fplus' "$tmp/rejected"
grep -Fq '2 passed, 1 failed' "$tmp/rejected"
mv tests/test_wrong.fplus "$tmp/example_error.fplus"
"$exe" test tests/nested/valid_test.fplus
"$exe" test "$project" | grep -F '2 passed, 0 failed'
print 'PASS test discovery, assertion failure and exit status'

echo sentinel >"$prefix/lib/fplusplus/sentinel"
expect_error "$top/uninstall.sh" --prefix "$prefix"
[[ -x "$exe" && -f "$prefix/lib/fplusplus/sentinel" ]]
mv "$prefix/lib/fplusplus/sentinel" "$tmp/extra"
mv "$exe" "$tmp/link"
ln -s "$tmp/target" "$exe"
expect_error "$top/uninstall.sh" --prefix "$prefix"
mv "$exe" "$tmp/unexpected"
mv "$tmp/link" "$exe"
"$top/uninstall.sh" --prefix "$prefix"
[[ ! -L "$exe" && ! -e "$prefix/lib/fplusplus" && -f "$prefix/bin/preserve" ]]
expect_value 16 ./build/main 4
print 'PASS guarded removal, unrelated files retained, built binary still runs'
