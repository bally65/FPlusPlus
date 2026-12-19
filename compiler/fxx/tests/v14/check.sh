#!/bin/zsh -f
# Native and LLVM differential tests. Keep all fixtures in a private directory.
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h:h:h}
f="$PWD/fpp"
p="$PWD/tests/v14"
mkdir -p build/v14
d=$(mktemp -d "$PWD/build/v14/cases.XXXXXXXX")
trap 'rm -rf -- "$d"' EXIT
export FPLUS_STDLIB="$PWD/stdlib" FPLUS_RUNTIME="$PWD/src/runtime"
modes=(cpu)
if [[ ${1:-} == --m5 ]];then modes+=(llvm);fi
expect_failure() {
  local text=$1;shift
  if "$@" > "$d/error.log" 2>&1;then
    print -u2 "Unexpected success for $*";exit 1
  fi
  if ! grep -Fq "$text" "$d/error.log";then
    print -u2 "Missing diagnostic '$text' for $*";head -10 "$d/error.log";exit 1
  fi
}
reject_source() {
  print -r -- "$1" > "$d/no.fplus"
  expect_failure "$2" "$f" check "$d/no.fplus"
  grep -Fq 'no.fplus:' "$d/error.log"
}
gfortran -std=f2018 -fcheck=all -O0 -J "$d" src/{tree,parser,lower,llvm,main}.f90 -o "$d/front"
for example in numeric fpclass tensors integers recursive control text containers records json_cases;do
  "$d/front" "$p/$example.fplus" cpu "$d/checked.f90" "$d/k"
  gfortran -std=f2018 -fcheck=all -ftrapv -ffp-contract=off -O0 -J "$d" "$d/checked.f90" -o "$d/checked"
  "$d/checked" > "$d/$example.expected"
  for mode in $modes;do
    "$f" build "$p/$example.fplus" --"$mode" -o "$d/program"
    "$d/program" > "$d/$example.$mode"
    cmp "$d/$example.expected" "$d/$example.$mode"
    if [[ $example == text ]];then
      path1="$d/中文 路徑 $mode"
      "$d/program" '台灣🙂' "$path1" > "$d/text.paths"
      printf '台灣🙂\n尾 ' > "$d/text.bytes"
      cmp "$d/text.bytes" "$path1"
      printf '台灣🙂\0尾' > "$d/raw.bytes"
      cmp "$d/raw.bytes" "$path1.raw"
      expect_failure 'choose a new filename' "$d/program" '台灣🙂' "$path1"
      cmp "$d/text.bytes" "$path1"
    elif [[ $example == integers ]];then
      "$d/program" 9223372036854775807 > "$d/int64.value"
      expect_failure 'integer overflow' "$d/program" 9223372036854775808
    fi
  done
  print -r -- "PASS $example checked + $modes"
done
reject_source 'print(i8(128))' 'integer overflow'
reject_source 'print(i64(-9223372036854775809))' 'integer overflow'
reject_source 'print(i16(2) + 0.5)' 'explicit conversion'
reject_source 'print([i8(1), 2])' 'mixed list'
reject_source 'print(arange(4)[::0])' 'zero step'
reject_source 'print(arange(4)[1:3:0])' 'zero step'
reject_source 'print(ones(3,4,1) + ones(2,4,1))' 'shapes differ'
reject_source 'print(ones(2,3,4) @ ones(5,4,2))' 'shapes differ'
reject_source 'break' 'break outside loop'
reject_source 'continue' 'continue outside loop'
reject_source $'def f(x: i64) -> i64:\n    return absent + x\nprint(2)' 'undefined variable'
reject_source $'def f(x: i64) -> i64:\n    if x < 0:\n        return x\nprint(1)' 'missing return'
reject_source $'def f(n: i64) -> i64:\n    return n\nprint(f(2.5))' 'explicit conversion'
reject_source $'def f(n):\n    continue\n    return n\nfor i in range(300):\n    print(f(i))' 'continue outside loop'
reject_source 'print("a" + bytes("x"))' 'concatenation'
reject_source 'print(read_text(2))' 'string path'
print 'PASS malformed programs, branch, index and type diagnostics'
cat > "$d/bounds.fplus" <<'FPL'
def descend(x: i64) -> i64:
    if x == 0:
        return 0
    return 1 + descend(x-1)
print(descend(int_arg(1)))
FPL
cat > "$d/range.fplus" <<'FPL'
s = 0
for i in range(arg(1), arg(2), arg(3)):
    s = s + i
print(s)
FPL
print -r -- 'print(read_text(text_arg(1)))' > "$d/bad_text.fplus"
for mode in $modes;do
  "$f" build "$p/overflow.fplus" --"$mode" -o "$d/over"
  for i in 1 2 3 4 5 6 10 11;do
    expect_failure 'integer overflow at line' "$d/over" "$i"
  done
  expect_failure 'shift count out of range' "$d/over" 7
  expect_failure 'integer division by zero' "$d/over" 8
  expect_failure 'fractional integer conversion' "$d/over" 9
  expect_failure 'fractional integer conversion' "$d/over" 12
  FPP_MAX_RECURSION=16 "$f" build "$d/bounds.fplus" --"$mode" -o "$d/bounds"
  "$d/bounds" 15 | awk '{if ($1!=15)exit 1}'
  expect_failure 'recursion limit' "$d/bounds" 16
  "$f" build "$d/range.fplus" --"$mode" -o "$d/range"
  "$d/range" 10 -1 -3 | awk '{if ($1!=22)exit 1}'
  expect_failure 'zero step' "$d/range" 1 2 0
  expect_failure 'exact integers' "$d/range" 1 2 0.5
  "$f" build "$d/bad_text.fplus" --"$mode" -o "$d/bad_text"
  for seq in c080 eda080 f0808080 f4908080 f09f99 e6be41 ff;do
    print -r -- "$seq" | xxd -r -p > "$d/nontext"
    expect_failure 'F++ ' "$d/bad_text" "$d/nontext"
  done
  print -r -- "PASS runtime errors and UTF-8 validation $mode"
done
awk 'BEGIN{printf "a = ["
  for(i=0;i<4096;i++)printf "%s%d",(i?",":""),i%10
  print "]"; print "assert sum(a) == 18420"
  print "s = 0";for(i=1;i<=100000;i++)print "s = s + 1"
  print "assert s == 100000"}' > "$d/capacity.fplus"
"$f" run "$d/capacity.fplus" --cpu
expect_failure 'FPP_MAX_LINES' env FPP_MAX_LINES=4096 "$f" check "$d/capacity.fplus"
expect_failure 'FPP_MAX_LINE_BYTES' env FPP_MAX_LINE_BYTES=1024 "$f" check "$d/capacity.fplus"
expect_failure 'FPP_MAX_NODES' env FPP_MAX_NODES=16 "$f" check "$d/capacity.fplus"
expect_failure 'FPP_MAX_STEPS' env FPP_MAX_STEPS=7000 "$f" check "$d/capacity.fplus"
expect_failure 'FPP_MAX_RANK' env FPP_MAX_RANK=3 "$f" check "$p/tensors.fplus"
print 'PASS synthetic capacity and configurable resource diagnostics'

"$p/cache.sh" "$@"

if [[ ${1:-} == --m5 ]]; then python3 "$p/session.py"; python3 "$p/xor_guard.py";fi

"$p/dynamic.sh" "$@"
