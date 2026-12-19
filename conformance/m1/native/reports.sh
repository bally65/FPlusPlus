#!/bin/zsh -f
# Run every shipped full language/XOR timing set and both matrix shapes.
emulate -LR zsh
setopt errexit nounset pipefail
cd "${0:A:h:h:h:h}"
d=$(mktemp -d "${TMPDIR:-/tmp}/fpp-report.XXXXXXXX")
trap 'rm -r -- "$d"' EXIT
if (( $#==0 ));then set -- cpu;fi
for backend in "$@";do
  [[ $backend == (cpu|llvm|debug|incremental|lto) ]] || exit 2
  for name in language matrix xor;do
    ./fpp build "benchmarks/$name/summarize.fplus" --std=m1 --"$backend" --deny-unsafe -o "$d/$name-$backend"
  done
  for folder in benchmarks/results/language/{m5opt1,m5opt2,m5opt3,m5opt4,m5pilot2,preview11,rust-m5,series1,series2,series12};do
    output=$(mktemp -d "$d/run.XXXXXXXX")
    cp "$folder/raw.csv" "$output/"
    "$d/language-$backend" "$output" > "$output/stdout"
    for f in measurements comparison rust strongest;do
      if [[ -f "$folder/$f.csv" || -f "$output/$f.csv" ]];then cmp "$output/$f.csv" "$folder/$f.csv";fi
    done
  done
  for folder in benchmarks/results/xor{,/guarded,/panel16};do
    output=$(mktemp -d "$d/run.XXXXXXXX")
    cp "$folder/raw.csv" "$output/"
    "$d/xor-$backend" "$output" > "$output/stdout"
    # The historical writer produces CRLF. Git checks out these CSVs as LF.
    sed $'s/\\r$//' "$output/summary.csv" > "$output/normalized"
    cmp "$output/normalized" "$folder/summary.csv"
  done
  for folder in benchmarks/results/matrix{,/seven};do
    output=$(mktemp -d "$d/run.XXXXXXXX")
    cp "$folder"/{system.txt,error.csv,raw.csv} "$output/"
    "$d/matrix-$backend" "$output" --numerics-only > "$output/stdout"
    for f in paired dimensions relative;do cmp "$output/$f.csv" "$folder/$f.csv";done
    [[ ! -e "$output/memory.csv" ]]
  done
  print "PASS $backend 10 language sets, 3 XOR sets, 2 matrix numerical replays"
done
