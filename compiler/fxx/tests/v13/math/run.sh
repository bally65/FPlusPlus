#!/bin/zsh
set -eu
cd ${0:A:h:h:h:h}
d=build/v13/math
p=tests/v13/math
mkdir -p "$d"
check_numbers() {
  awk '
  function abs(x){return x<0?-x:x}
  NR==FNR {for(i=1;i<=NF;i++) expected[++n]=$i; next}
  {for(i=1;i<=NF;i++) {
    ++j
    if(j>n || $i !~ /^[-+]?[0-9]*[.]?[0-9]+([eE][-+]?[0-9]+)?$|^[-+]?[0-9]+[.]([eE][-+]?[0-9]+)?$/ ||
       abs($i-expected[j])>2e-6*abs(expected[j])+1e-37) {
      print "Mismatch",j,"got",$i,"expected",expected[j]; failed=1
    }
  }}
  END{if(j!=n || failed) exit 1; print n,"numbers PASS"}' "$1" "$2"
}
for name in numerics module;do
  ./fpp run "$p/$name.fplus" --cpu > "$d/$name.cpu"
  check_numbers "$p/$name.expected" "$d/$name.cpu"
  if [[ ${1:-} == --m5 ]]; then
    ./fpp run "$p/$name.fplus" --llvm > "$d/$name.llvm"
    check_numbers "$p/$name.expected" "$d/$name.llvm"
  fi
done
for expr in 'transpose(ones(2))' 'dim(ones(2),1)' 'len(1)' 'min(1)' 'max(ones(2),ones(3))' \
           'atan2(1)' 'hypot(ones(3),ones(2))' 'variance(1)' 'softmax(0)' 'flatten(4)' 'argmax(5)'; do
  print -r -- "print($expr)" > "$d/invalid.fplus"
  if ./fpp check "$d/invalid.fplus" > "$d/log" 2>&1; then
    print -u2 "Expected a compile error for $expr"; exit 1
  fi
  grep -Fq 'invalid.fplus:1:' "$d/log"
done
print 'PASS 11 rejected expressions'
if [[ ${1:-} == --m5 ]]; then
  ./fpp run "$p/gpu.fplus" --cpu > "$d/maps.cpu"
  ./fpp run "$p/gpu.fplus" --gpu > "$d/maps.gpu" 2> "$d/metal.log"
  grep -q 'F++ Metal fx' "$d/metal.log"
  check_numbers "$d/maps.cpu" "$d/maps.gpu"
fi
