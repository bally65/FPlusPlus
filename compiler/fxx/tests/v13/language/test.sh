#!/bin/zsh
set -eu
set -o pipefail
cd ${0:A:h:h:h:h}
base=$PWD
mkdir -p build/v13
d=$(mktemp -d "$PWD/build/v13/lang.XXXXXXXX")
c="$base/fpp"
gfortran -fcheck=all -g -std=f2018 -O0 -J "$d" src/{tree,parser,lower,llvm,main}.f90 -o "$d/checker"
export FPLUS_STDLIB="$base/stdlib"
"$d/checker" tests/v13/language/control.fplus cpu "$d/control.f90" "$d/dev"
gfortran -std=f2018 -fcheck=all -g "$d/control.f90" -o "$d/checked"
"$d/checked" -2
"$c" build tests/v13/language/control.fplus --cpu -o "$d/main"
for n in -2 0 1 3.5;do "$d/main" "$n";done
if [[ ${1:-} == --m5 ]];then
  "$c" run tests/v13/language/control.fplus --llvm -- -3
fi
print 'PASS scalar and array branches, function returns, loops, indexing, three range forms'
"$c" build samples/full/data.fplus -o "$d/table" --cpu
"$d/table" samples/full/data.csv "$d/out.csv"
awk -F, 'NF!=2 || $1!=2*NR-4.5 || $2!=2*NR-3.5 {exit 1} END {if(NR!=3)exit 1}' "$d/out.csv"
cp "$d/out.csv" "$d/before"
if "$d/table" samples/full/data.csv "$d/out.csv" >"$d/log" 2>&1;then exit 1;fi
grep -q 'new filename' "$d/log"
cmp "$d/before" "$d/out.csv"
"$d/table" "$d/out.csv" "$d/out2.csv"
for bad in '1,2,3' ',2' '2,' 'NaN,2' '1+2,4' '1e,3';do
  print -r -- "$bad" >"$d/invalid.csv"
  print '1,2\n3,4' >>"$d/invalid.csv"
  if "$d/table" "$d/invalid.csv" "$d/bad.out" > "$d/log" 2>&1;then exit 1;fi
  [[ ! -e "$d/bad.out" ]]
done
print 'PASS CSV round trip, no overwrite, six bad input checks'
cd "$d"
print 'def helper(x):\n    return x * x' > mathlib.fplus
print 'from mathlib import helper\ndef f(x):\n    return helper(x) + 1' > model.fplus
print 'from model import f\nassert f(4) == 17\nprint("it'\''s #2")' > main.fplus
"$c" main.fplus |grep -F "it's #2"
bad() {
  print -r -- "$1" > bad.fplus
  if "$c" run bad.fplus --cpu >log 2>&1;then print -r -- "incorrect acceptance: $1";exit 1;fi
  grep -Fq "$2" log || { cat log;exit 1; }
}
bad $'from model import f\nprint(helper(4))' 'unknown function'
bad $'from model import absent\nprint(1)' 'no function'
print 'from model import f\ndef g(x):\n    return f(x)' > loop.fplus
print 'from loop import g\ndef f(x):\n    return g(x)' > model.fplus
bad $'from model import f\nprint(f(1))' 'cycle'
print 'def f(x):\n    return x + outside' > model.fplus
bad $'from model import f\noutside = 5\nprint(f(1))' 'undefined variable'
bad 'print(arg(1))' 'missing or invalid argument'
bad 'print([3, 4][arg(1, 1.5)])' 'index out of bounds'
bad 'assert [1,0,3]' 'assertion failed'
bad $'if 1:\n    x = 2\nelse:\n    x = [2,3]\nprint(x)' 'incompatible shapes'
bad $'if 0:\n    x = 1\nprint(x)' 'undefined variable'
bad $'for i in range(1,3,0):\n    print(i)' 'zero step'
bad 'print([1,2][2:1])' 'slice out of bounds'
print 'PASS nested imports, privacy, cycle and runtime error checks'
print 'a = [3,4]\nb = unknown(3)\nnorm(a)\n:reset\n6 * 7\n:q' | "$c" repl >out 2>err
grep -q 'unknown function' err
awk 'NR==1 && $1!=5 {exit 1} NR==2 && $1!=42 {exit 1} END{if(NR!=2)exit 1}' out
echo 'PASS REPL recovery and reset'
