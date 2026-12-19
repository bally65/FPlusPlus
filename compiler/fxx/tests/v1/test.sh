#!/bin/zsh
set -eu
cd ${0:A:h:h:h}
d=build/v1/test
mkdir -p $d
f=./fpp
$f --version
gfortran -std=f2018 -O0 -fcheck=all -Wall -J "$d" src/{tree,parser,lower,llvm,main}.f90 -o "$d/debug"
check_values() {
  local want=$1
  awk -v want="$want" 'BEGIN{n=split(want,a," ");j=0}
  {for(i=1;i<=NF;i++){j++; if(j>n || $i !~ /^[-+0-9.eE]+$/ || $i+0!=a[j]+0)exit 1}}
  END{if(j!=n)exit 1}' "$d/output" || { cat "$d/output"; echo "expected $want";exit 1; }
}
positive() {
  "$d/debug" "$1" cpu "$d/host.f90" "$d/device.f90"
  gfortran -fcheck=all -std=f2018 -O0 "$d/host.f90" -o "$d/host"
  "$d/host" >"$d/output"
  check_values "$2"
  $f run "$1" --cpu >"$d/output"
  check_values "$2"
  echo "PASS $1 debug + release"
}
positive samples/hello.fplus '0 1 3 5 31 2.25'
positive samples/matrix.fplus '13 16 40 52 40 23 276'
positive samples/quick.fplus '22 28 49 64 91 25'
positive samples/loop.fplus '20 12 20 28'
positive samples/gpu.fplus '0 2.5 524288 274878169088'
positive samples/network.fplus '6 0 0 2'
positive samples/tensor.fplus '6 4.5 1 2 3 4 5 6 7 8'
cat > "$d/tail.fplus" <<'SRC'
a = ones(3,7)
b = ones(7,19)
c = a @ b
print(c[2,18])
print(sum(c))
print(sum(ones(8,13) @ ones(13,24)))
print(sum(f64(ones(6,13)) @ f64(ones(13,32))))
print(sum(a @ ones(7)))
print(7 / 2)
print(-2 ** 2)
print(2 + 3 * 4)
print(sum(sqrt([4, 9, 16])))
print(abs(-2) + exp(0) + tanh(0))
SRC
positive "$d/tail.fplus" '7 399 2496 2496 21 3.5 -4 14 9 3'
cat > "$d/scope.fplus" <<'SRC'
a = 7
def get(x):
    return a + x
def outer(a):
    return get(a)
print(outer(5))
SRC
positive "$d/scope.fplus" '12'
negative() {
  print -r -- "$1" > "$d/error.fplus"
  if "$d/debug" "$d/error.fplus" cpu "$d/host.f90" "$d/device.f90" >"$d/stdout" 2>"$d/stderr"; then
    print "accepted: $1";exit 1
  fi
  grep -Fq "$2" "$d/stderr" || { cat "$d/stderr";exit 1; }
  grep -q 'error.fplus:' "$d/stderr"
}
negative 'print([[1,2],[3]])' 'ragged list'
negative 'print(ones(3)+zeros(2))' 'shapes differ'
negative 'print(ones(3,1) @ ones(3,2))' 'inner dimensions differ'
negative 'print(reshape(ones(3),2,2))' 'element count'
negative 'print(ones(0))' 'invalid size'
negative 'print(unknown)' 'undefined variable'
negative 'print(2/0)' 'division by zero'
negative 'print(ones(8)[8])' 'out of bounds'
negative 'print(ones(8)[-1])' 'invalid size'
negative 'print(ones(65536,65536))' 'element limit'
negative 'print(4 ** 40)' 'power'
negative 'print(2.3e)' 'numeric literal'
negative 'print(1); stop' 'unexpected text'
negative $'def f(x):\n    return f(x)\nprint(f(1))' 'recursive'
negative $'def f(x):\n  return x\nprint(f(1))' 'indent block'
negative $'def bad(x,x):\n    return x\nprint(bad(3,1))' 'duplicate parameter'
negative $'for i in range(4.5):\n    print(i)' 'integers'
# Large ranges execute without compile-time unrolling.
print -r -- $'n = 0\nfor i in range(257):\n    n = n + 1\nprint(n)' > "$d/runtime-range.fplus"
positive "$d/runtime-range.fplus" '257'
negative "print(ones(3)" 'expected )'
echo 'PASS 18 invalid programs'
$f build samples/quick.fplus --cpu -o "$d/native demo"
"$d/native demo" >"$d/output"
check_values '22 28 49 64 91 25'
echo 'PASS native build'
if [[ ${1:-} == --m5 ]]; then
  llvm=${LLVM_BIN:-/opt/homebrew/opt/llvm/bin}
  $f llvm samples/quick.fplus -o "$d/quick.ll"
  "$llvm/llvm-as" "$d/quick.ll" -o "$d/quick.bc"
  $f ir samples/map.fplus -o "$d/direct.ll"
  "$llvm/llvm-as" "$d/direct.ll" -o "$d/direct.bc"
  echo 'PASS both LLVM paths'
  for sample in hello network gpu; do
    $f run samples/$sample.fplus --cpu >"$d/cpu"
    $f run samples/$sample.fplus --gpu >"$d/gpu" 2>"$d/log"
    grep -q 'F++ Metal fx' "$d/log"
    cmp "$d/cpu" "$d/gpu"
    echo "PASS CPU and GPU printed results $sample"
  done
  $f build samples/gpu.fplus --auto -o "$d/dispatch" 2>"$d/log"
  "$d/dispatch" >"$d/output" 2>"$d/runlog"
  check_values '0 2.5 524288 274878169088'
  grep 'F++ Metal fx' "$d/runlog"
  echo 'PASS auto dispatch'
  cat > "$d/chain.fplus" <<'SRC'
x = arange(65539)
u = x * 0.25
v = relu(0.5 * u - 3.5)
print(u)
print(v + u * 3.0)
SRC
  "$f" "$d/chain.fplus" --cpu >"$d/cpu"
  "$f" "$d/chain.fplus" --gpu >"$d/gpu" 2>"$d/runlog"
  cmp "$d/cpu" "$d/gpu"
  [[ $(wc -w < "$d/gpu") -eq 131078 ]]
  [[ $(grep -c 'F++ Metal fx' "$d/runlog") -eq 2 ]]
  echo 'PASS 131078 printed values in two kernels, including tail'
fi
