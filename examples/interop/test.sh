#!/bin/zsh -f
emulate -LR zsh
setopt errexit nounset pipefail
cd ${0:A:h}
f=../../fpp
cc=${CC:-clang}
cxx=${CXX:-clang++}
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
if [[ $OSTYPE == darwin* ]];then
  export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-$(sw_vers -productVersion | cut -d. -f1-2)}
  ext=dylib
  shared=(-dynamiclib "-Wl,-install_name,$d/bridge.dylib")
else
  ext=so
  shared=(-shared -fPIC)
fi
modes=(cpu debug incremental lto)
if [[ ${1:-} == --m5 ]];then modes+=(llvm);fi
"$cc" -std=c11 -O2 -c provider.c -o "$d/provider.o"
"$cxx" -std=c++17 -O2 "$shared[@]" boundary.cpp -o "$d/bridge.$ext"
for mode in $modes;do
  "$f" build use_c.fplus --"$mode" --link "$d/provider.o" -o "$d/import"
  "$f" build use_cpp.fplus --"$mode" --link "$d/bridge.$ext" -o "$d/exception"
  for j in {1..10};do
    "$d/import" > "$d/out"
    grep -q ffi-import-pass "$d/out"
    "$d/exception" > "$d/out"
    grep -q cpp-boundary-pass "$d/out"
  done
  for j in 1 2;do
    if "$d/import" "$j" >"$d/err" 2>&1;then exit 1;fi
    grep -Fq 'C string' "$d/err"
  done
  print "PASS $mode C object and C++ library, 10 each, 2 rejected strings"
done
"$f" header library.fplus -o "$d/fpp_abi.h"
"$f" shared library.fplus -o "$d/libvalue.$ext"
"$f" archive library.fplus -o "$d/libvalue.a"
"$cc" -Wall -Wextra -Werror -I "$d" -std=c11 -c consumer.c -o "$d/consumer.o"
"$cxx" -Wall -Wextra -Werror -I "$d" -x c++ -std=c++17 -c consumer.c -o "$d/cpp.o"
for obj in consumer cpp;do
  for kind in a "$ext";do
    gfortran "$d/$obj.o" "$d/libvalue.$kind" -Wl,-rpath,"$d" -o "$d/test"
    for j in {1..10};do
      "$d/test" > "$d/out"
      grep -q ffi-export-pass "$d/out"
    done
    print "PASS $obj header, linked $kind, 10 calls"
  done
done
bad() {
  printf '%s\n' "$1" >"$d/invalid.fplus"
  if "$f" check "$d/invalid.fplus" >"$d/out" 2>&1;then exit 1;fi
  grep -Fq "$2" "$d/out" || { cat "$d/out";exit 1; }
}
bad 'unsafe extern def wrong(x: i32) -> i32 = "bad()"' 'invalid external symbol'
bad 'unsafe extern def wrong(x: dict[str,i64]) -> i32 = "bad"' 'unsupported C boundary'
bad 'unsafe extern def wrong(x: closure[str,i64,i64]) -> i32 = "bad"' 'unsupported C boundary'
bad $'cstruct Invalid:\n    data: str' 'cstruct needs interoperable fields'
bad $'p=null_ptr()\nprint(p+1)' 'arithmetic on a pointer'
bad $'p=null_ptr()\nprint(p)' 'cannot print an opaque pointer'
bad 'unsafe extern def bad(x: fn[str,i64]) -> void = "bad"' 'C callbacks require'
print 'PASS rejected 7 malformed or incompatible declarations and pointer uses'
