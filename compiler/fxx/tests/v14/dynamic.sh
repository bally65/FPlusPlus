#!/bin/zsh -f
# Build each case once. The same executable must accept every tested shape.
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h:h:h}
p=$PWD/tests/v14
folder=$(mktemp -d)
trap 'rm -rf -- "$folder"' EXIT
modes=(debug cpu)
if [[ ${1:-} == --m5 ]];then modes+=(llvm);fi
reject() {
  local expected=$1
  shift
  if "$@" >"$folder/rejected" 2>&1;then
    print -ru2 "unexpected success $*";exit 1
  fi
  grep -Fq "$expected" "$folder/rejected" || { cat "$folder/rejected";exit 1; }
}
printf '1.25,2.0,3\r\n4.5,5.625,6' > "$folder/甲.csv"
for mode in $modes;do
  ./fpp build "$p/transforms.fplus" --"$mode" -o "$folder/transform"
  for dims in '1 1' '2 3' '4 9' '8 33' '16 64' '32 97' '64 7';do
    "$folder/transform" ${=dims} >"$folder/output"
    grep -Fq 'transforms-pass' "$folder/output"
  done
  ./fpp build "$p/transform_errors.fplus" --"$mode" -o "$folder/invalid"
  reject 'Walsh length' "$folder/invalid" 1
  reject 'XOR product inner dimensions' "$folder/invalid" 2
  reject 'radix-2 length' "$folder/invalid" 3
  reject 'radix-2 table' "$folder/invalid" 4
  reject 'matmul inner dimensions differ' "$folder/invalid" 5
  for i in 6 8 9;do reject 'tensor index out of bounds' "$folder/invalid" "$i";done
  reject 'fractional integer conversion' "$folder/invalid" 7
  for i in 10 11;do reject 'CSR column index' "$folder/invalid" "$i";done
  for i in 12 15;do reject 'CSR row order' "$folder/invalid" "$i";done
  for i in 13 14;do reject 'CSR row endpoints' "$folder/invalid" "$i";done
  reject 'CSR dimensions' "$folder/invalid" 16
  print "PASS transformations, 7 sizes, 16 rejection cases $mode"
  ./fpp build "$p/dynamic.fplus" --"$mode" -o "$folder/dynamic"
  for dims in '1 1 1' '2 1 5' '3 5 2' '5 11 4' '1 17 1' '9 32 3' '4 8 2' '7 9 2' '4 19 11' '3 127 1';do
    "$folder/dynamic" ${=dims} |grep -Fq 'dynamic-pass'
  done
  ./fpp build "$p/seven.fplus" --"$mode" -o "$folder/seven"
  for dims in '1 2 3' '2 1 7' '13 4 1' '4 8 3' '33 19 17' '4 5 7' '16 16 16' '7 9 15' '33 36 17' '64 64 64';do
    "$folder/seven" ${=dims} |grep -Fq 'seven-pass'
  done
  ./fpp build "$p/runtime_csv.fplus" --"$mode" -o "$folder/csv"
  "$folder/csv" "$folder/甲.csv" "$folder/data-$mode.csv" |grep -Fq 'csv-pass'
  for text in '1,2\n3\n' '1,,3\n1,2,3\n' '1,NaN\n' '';do
    printf '%b' "$text" > "$folder/bad.csv"
    if "$folder/csv" "$folder/bad.csv" "$folder/badout" >"$folder/rejected" 2>&1;then exit 1;fi
    [[ ! -e "$folder/badout" ]]
  done
  ./fpp build "$p/dynamic_errors.fplus" --"$mode" -o "$folder/errors"
  for i in 1 2 11;do reject 'tensor index out of bounds' "$folder/errors" "$i";done
  reject 'zero step in tensor slice' "$folder/errors" 3
  reject 'empty tensor slice' "$folder/errors" 4
  reject 'tensor broadcast mismatch' "$folder/errors" 5
  reject 'matmul inner dimensions differ' "$folder/errors" 6
  reject 'reshape changes element count' "$folder/errors" 7
  reject 'fractional integer conversion' "$folder/errors" 8
  reject 'tensor dimension' "$folder/errors" 9
  reject 'tensor axis out of range' "$folder/errors" 10
  reject 'dot shapes differ' "$folder/errors" 12
  reject 'invalid tensor dimension' "$folder/errors" 0 0
  reject 'tensor element limit' "$folder/errors" 0 100000000
  ./fpp run ../../examples/test_expression.fplus --"$mode" | grep -Fq expression-pass
  print "PASS dynamic tensors, seven products, CSV, 14 rejected shapes and expression checker $mode"
done
if [[ ${1:-} == --m5 ]];then "$p/sme.sh";fi
for mode in $modes;do
  for q in 1 5 8;do
    if [[ $q == 1 ]];then ./fpp build ../../examples/tensor_certificate.fplus --"$mode" -o "$folder/proof";fi
    "$folder/proof" "$q" | grep -F 'basis pairs' >/dev/null
  done
done
if [[ ${1:-} == --m5 && $OSTYPE == darwin* && $(sysctl -n hw.optional.arm.FEAT_SME 2>/dev/null) == 1 ]];then
  ./fpp run "$p/sme_host.fplus" --sme --stats >"$folder/host" 2>"$folder/report"
  grep -q 'sme-host-pass' "$folder/host"
  grep -q '4 products, 2 kernels' "$folder/report"
  ./fpp run "$p/seven_sme.fplus" --sme --stats >"$folder/strided" 2>"$folder/seven"
  grep -q 'seven-sme-pass' "$folder/strided"
  grep -q '6 products, 3 kernels' "$folder/seven"
  print 'PASS SME host kernel reuse and strided seven-product kernels'
fi
