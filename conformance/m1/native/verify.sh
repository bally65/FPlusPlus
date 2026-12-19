#!/bin/zsh -f
# Keep independent answer digests for the historical reports. No Python runtime.
emulate -LR zsh
setopt errexit nounset pipefail
here=${0:A:h}
cd "$here/../../.."
d=$(mktemp -d "${TMPDIR:-/tmp}/fpp-native.XXXXXXXX")
trap 'rm -r -- "$d"' EXIT
export GFORTRAN_ERROR_BACKTRACE=0
digest() {
  local value
  value=$(openssl dgst -sha256 -r "$1")
  [[ ${value[1,64]} == "$2" ]] || { print -u2 -- "unexpected SHA-256 for ${1:t}";exit 1; }
}
reject() {
  local why="$1" rc=0
  shift
  "$@" >"$d/bad.out" 2>"$d/bad.err" || rc=$?
  [[ $rc == 1 && ! -s "$d/bad.out" ]] && grep -qF -- "$why" "$d/bad.err" || {
    print -u2 "expected rejection for $why (status $rc)";head -6 "$d/bad.err" >&2;exit 1; }
}
binary() {
  local key=$1
  local program="$d/$key" file="$d/$key.bin"
  "$program" 0 "$file" > "$file.b64"
  digest "$file" 40aff2e9d2d8922e47afd4648e6967497158785fbd1da870e7110266bf944880
  # Base64 encodings of every prefix of bytes 0..255, one line per prefix.
  digest "$file.b64" 5b6b0707e302ec7c5ac9acd50170a111a94b8a90fbaf6814824a211b879a3c80
  reject 'byte value out of range' "$program" 1 "$file"
  reject 'byte value out of range' "$program" 2 "$file"
  reject 'byte index out of bounds' "$program" 3 "$file"
  reject 'byte index out of bounds' "$program" 4 "$file"
  reject 'invalid UTF-8' "$program" 5 "$file"
  if [[ $key == seed ]];then
    if "$program" 6 "$file" >"$d/bad.out" 2>"$d/bad.err";then exit 1;fi
  else
    reject 'cannot create output file' "$program" 6 "$file"
  fi
  digest "$file" 40aff2e9d2d8922e47afd4648e6967497158785fbd1da870e7110266bf944880
  print "PASS $key byte operations, all 257 prefixes and six refusals"
}
printf 'x=base64_encode(bytes("a")*16)\nprint("bad")\n' > "$d/limit.fplus"
if (( $#==0 ));then set -- cpu;fi
for mode in "$@";do
  [[ $mode == (cpu|llvm|debug|incremental|lto) ]] || exit 2
  flags=("--$mode" --std=m1 --deny-unsafe)
  ./fpp build "$here/binary.fplus" "$flags[@]" -o "$d/$mode"
  binary "$mode"
  ./fpp run "$here/decimal.fplus" "$flags[@]" > "$d/decimal-$mode"
  digest "$d/decimal-$mode" d9414f1a402299175bae02942853aa1cb639e7a65edba0622fd561a286967170
  print "PASS $mode 18416 shortest decimals and exact round trips"
  ./fpp build "$here/tabular.fplus" "$flags[@]" -o "$d/check-$mode"
  prog="$d/check-$mode"
  "$prog" 0 |grep -Fx 'PASS tabular and wire formats'
  for num in 1 2 3 4 5 8 9 10;do reject 'assertion failed' "$prog" "$num";done
  reject 'decimal digit count out of range' "$prog" 6
  reject 'expected finite decimal value' "$prog" 7
  reject 'byte value out of range' "$prog" 11
  reject 'significant digit count out of range' "$prog" 12
  reject 'expected finite decimal value' "$prog" 13
  FPP_MAX_TEXT_BYTES=16 ./fpp build "$d/limit.fplus" "$flags[@]" -o "$d/limit-$mode"
  reject 'text byte limit' "$d/limit-$mode"
  print "PASS $mode fourteen data, type and resource controls"
done
./fpp self build "$here/binary.fplus" -o "$d/seed"
binary seed
./fpp build benchmarks/summarize.fplus --std=m1 --cpu --deny-unsafe -o "$d/sum"
"$d/sum" benchmarks/results > "$d/table"
digest "$d/table" 6071c5c94157fe7fa9858ff157496609327425dff43e4d480ac471cc6f560c4b
"$d/sum" benchmarks/results/repeat > "$d/table"
digest "$d/table" 59a10bd8e92e74542b092745bee438616125c0e197c0512a25ae60ac5e3b588f
tools/report/build.sh --check
./fpp run tools/report/m1_chart.fplus --std=m1 --cpu --deny-unsafe
./fpp run "$here/times.fplus" --std=m1 --cpu --deny-unsafe > "$d/summary.csv"
cmp "$d/summary.csv" benchmarks/results/native/summary.csv
print 'PASS two numerical summaries, 48 entries and 24 plotted comparisons'
