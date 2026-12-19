# Shared inputs and normalized host translations for the two PE targets.
cat > "$out/project/operation.fplus" <<'EOF'
def fib(n: i64) -> i64:
    if n<=1:
        return n
    return fib(n-1)+fib(n-2)
EOF
cat > "$out/project/main.fplus" <<'EOF'
import operation as math
from json import json_parse
n=int_arg(1,9)
assert n>=1 and n<=16
data=f64(reshape(arange(n*3),n,3))
b=data@f64(ones(i64(3)))
assert b[n-1]==9*f64(n)-6
doc=json_parse('{"key":"a","n":13}')
assert doc.ok
assert doc.values["/key"]=="a" and doc.values["/n"]=="13"
assert len("台灣") == 2
print(math.fib(n))
EOF
cat > "$out/project/invalid.fplus" <<'EOF'
print(missing_value)
EOF
cat > "$out/project/native.fplus" <<'EOF'
unsafe extern def probe(x: f64) -> f64 = "fabs"
print(probe(-1))
EOF
cp compiler/fxx/tests/v14/{integers,control,recursive,tensor_paths,fields,axis,lanes,range64}.fplus "$out/project/"
export FPLUS_BUILD_DIR="$w/compiler"
apps=(main control integers recursive tensor_paths fields axis lanes range64)
for app in "$apps[@]";do
  ./fpp emit "$out/project/$app.fplus" -o "$out/reference/$app.f90"
done
LC_ALL=C awk '{printf "%s\r\n", $0}' compiler/fxx/tests/platform/windows-ci.cmd > "$out/windows-ci.cmd"
mkdir "$out/seed"
cp compiler/fxx/tools/bootstrap/{seed.fplus,scanner.fplus,stage0.f90,runtime.f90,summary.fplus} "$out/seed/"
