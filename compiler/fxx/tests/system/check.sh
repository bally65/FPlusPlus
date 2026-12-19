#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h:h:h}
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
modes=(cpu debug)
if [[ ${1:-} == --m5 ]];then modes+=(llvm incremental lto);fi
for mode in $modes;do
  ./fpp build tests/system/empty.fplus --"$mode" -o "$d/args"
  "$d/args" a '' b > "$d/out"
  grep -q 'empty-arg-pass' "$d/out"
  ./fpp build tests/system/scoped.fplus --"$mode" --system -o "$d/scoped"
  for i in {1..10};do
    "$d/scoped" "$((i*128))" > "$d/out"
    grep -q -- 'scoped-pass' "$d/out"
  done
  print -r -- "PASS $mode scoped buffers and matrices, 7040 iterations"
  for case in memory_cases process_cases file_cases;do
    ./fpp build "tests/system/$case.fplus" --"$mode" --system -o "$d/check"
    for i in {1..10};do
      work="$d/$mode-$case-$i";mkdir "$work"
      "$d/check" "$work" > "$d/out"
      grep -q -- '-pass' "$d/out"
    done
    print -r -- "PASS $mode $case x10"
  done
done
python3 tests/system/stress.py "$d/stress.csv" --runs 10 --modes $modes
python3 ../../examples/workers/verify.py "$d/workers.csv" $modes
print 'PASS checked buffers, IPC, thread pool and deterministic worker output'
