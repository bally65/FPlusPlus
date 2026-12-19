#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h:h:h}
f="$PWD/fpp"
mkdir -p build/v14
p=$(mktemp -d "$PWD/build/v14/cache.XXXXXXXX")
trap 'rm -rf -- "$p"' EXIT
export FPLUS_BUILD_DIR="$p/build path"
main="$p/main.fplus"
print 'from tools import inc\nprint(inc(int_arg(1)))' > "$main"
print 'def inc(x: i64) -> i64:\n    return x + 1' > "$p/tools.fplus"
check() {
  local want=$1 status_text=$2 arg=$3 mode=$4
  "$f" run "$main" --stats --cache "$mode" -- "$arg" > "$p/result" 2>"$p/log"
  grep -F "cache $status_text " "$p/log" >/dev/null
  grep -F 'files=2' "$p/log" >/dev/null
  awk -v n="$want" 'NR==1{if($1!=n)exit 1}END{if(NR!=1)exit 1}' "$p/result"
}
check 42 miss 41 --cpu
check 123 hit 122 --cpu
check 42 miss 41 --debug
print 'def inc(x: i64) -> i64:\n    return x + 2' > "$p/tools.fplus"
check 43 miss 41 --cpu
id=$(awk '/cache miss/{print $4}' "$p/log")
print 'corrupt test artifact' > "$FPLUS_BUILD_DIR/host-cache/$id"
check 44 miss 42 --cpu
check 50 hit 48 --cpu
if [[ ${1:-} == --m5 ]];then
  check 7 miss 5 --llvm
  check 8 hit 6 --llvm
fi
print 'def inc(x: i64) -> i64:\n    return x + bad' > "$p/tools.fplus"
if "$f" run "$main" --stats --cache --cpu -- 1 > "$p/malformed" 2>&1;then exit 1;fi
grep -Fq 'tools.fplus:2:' "$p/malformed"
print 'PASS cache key, executable integrity, imports, live arguments and debug separation'
