#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
p=${0:A:h}
cd "${p:h:h}"
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
types=(debug cpu)
if [[ ${1:-} == --m5 ]];then types+=(llvm);fi
reject() {
  local expected=$1
  printf '%s\n' "$2" >"$d/invalid.fplus"
  if ./fpp check "$d/invalid.fplus" >"$d/err" 2>&1;then cat "$d/invalid.fplus";exit 1;fi
  grep -Fq "$expected" "$d/err" || { cat "$d/err";exit 1; }
}
reject "requires a function returning Result" 'a=err("invalid")'
reject "try requires a Result" $'def f(x: i64) -> Result[i64]:\n    return ok(try(x))'
reject "err expects a message" $'def f(x: i64) -> Result[i64]:\n    return err(x)'
reject "outer block" $'def closer() -> i64:\n    return i64(1)\ndefer closer()'
reject "outer block" $'def f(x: i64) -> i64:\n    if x:\n        defer f(0)\n    return x'
reject "direct typed" $'def f(x: i64) -> i64:\n    defer x + 2\n    return x'
reject "function values require" $'def f(x):\n    return x\nh=f'
reject "function value argument count" $'def f(x: i64) -> i64:\n    return x\nh=f\na=h()'
reject "incompatible" $'def f(x: i64) -> i64:\n    return x\ndef g(h: fn[f64,f64]) -> f64:\n    return h(2)\na=g(f)'
reject "no accessible members" $'def f(x: i64) -> i64:\n    return x\nh=f\nprint(h.tag)'
print 'PASS 10 invalid Result, defer and callable programs'
export FPLUS_STDLIB="$PWD/stdlib"
gfortran -std=f2018 -O0 -fcheck=all -J "$d" src/{tree,parser,lower,llvm,main}.f90 -o "$d/parser"
for example in generic unsigned callable results stack;do
  "$d/parser" "$p/$example.fplus" cpu "$d/output.f90" "$d/device"
done
for mode in $types;do
  ./fpp build "$p/results.fplus" --"$mode" -o "$d/result"
  ./fpp build "$p/callable.fplus" --"$mode" -o "$d/fn"
  ./fpp build "$p/stack.fplus" --"$mode" -o "$d/stack"
  for t in {1..10};do
    "$d/result" "$d/$mode$t" >"$d/out"
    grep -q result-pass "$d/out"
    "$d/fn" $((t%2)) >"$d/out"
    grep -q callable-pass "$d/out"
  done
  for test in 0 1;do
    if "$d/stack" "$test" >"$d/trace" 2>&1;then exit 1;fi
    grep -Fq 'in call_func at stack.fplus:14' "$d/trace"
    if [[ $test == 0 ]];then
      grep -Fq 'value of failed Result at line 8' "$d/trace"
      grep -Fq 'in unwrap at stack.fplus:8' "$d/trace"
      grep -Fq 'in main at stack.fplus:22' "$d/trace"
      [[ $(grep -c 'in recurse at' "$d/trace") == 3 ]]
    else
      grep -Fq 'integer overflow at line 11' "$d/trace"
      grep -Fq 'in main at stack.fplus:24' "$d/trace"
    fi
    grep -E '^F\+\+|^  in' "$d/trace"
  done
  print "PASS $mode closures, Result, try, defer, stack traces"
done
python3 "$p/budgets.py" "$@"
python3 "$p/unreferenced.py"
python3 "$p/generic_check.py" $types
python3 "$p/unsigned_check.py" $types
python3 "$p/modules.py"
if [[ ${1:-} == --m5 ]];then
  python3 "$p/repl_compare.py"
  python3 "$p/arrays_session.py"
fi
