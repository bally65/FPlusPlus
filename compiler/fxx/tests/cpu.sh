#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p build
fc=${FC:-gfortran}
"$fc" -std=f2018 -O0 -g -fcheck=all -Wall -Wextra fxx.f90 -o build/checker
for example in dot vector; do
    build/checker examples/"$example".fxx >build/"$example".f90
    ./fxx examples/"$example".fxx >build/release.f90
    cmp build/"$example".f90 build/release.f90
    "$fc" -std=f2018 -O2 -fcheck=all -J build build/"$example".f90 tests/check_"$example".f90 -o build/test
    build/test
done
cat >build/case.fxx <<'SRC'
!$FXX template demo<real t, int n> ! comment
subroutine @name()
  use iso_c_binding
  implicit none
  @T :: a(@N)
  a=real(1,kind=@kind_t)  ! @missing
  print *, "double ""@name""", 'don''t @touch', a(1)
end subroutine
!$fxx end
!$FXX instantiate DEMO<F64, 8> As sample
SRC
build/checker build/case.fxx >build/case.f90
grep -q 'kind=c_double' build/case.f90
grep -q '""@name""' build/case.f90
grep -q '! @missing' build/case.f90
"$fc" -std=f2018 -fsyntax-only build/case.f90
# Exercise the growing input array.
awk 'BEGIN { for(i=0;i<270;i++)print "! line "i }' >build/pass.f90
build/checker build/pass.f90 >build/result
cmp build/pass.f90 build/result
bad() {
    printf '%s\n' "$2" >build/invalid.fxx
    if build/checker build/invalid.fxx >build/result 2>build/error; then echo "accepted invalid $1"; exit 1; fi
    test ! -s build/result
    if ! grep -Fq "$1" build/error; then cat build/error; exit 1; fi
}
t='!$fxx template fun<real T, int N>
subroutine @name()
end subroutine
!$fxx end'
use='!$fxx instantiate fun<f32,3> as run'
bad 'real constraint failed' "$t
!\$fxx instantiate fun<i32,2> as xyz"
bad 'expected positive integer' "$t
!\$fxx instantiate fun<f64,0> as xyz"
bad 'expected positive integer' "$t
!\$fxx instantiate fun<f64,-1> as xyz"
bad 'integer out of range' "$t
!\$fxx instantiate fun<f64,999999999999999999> as xyz"
bad 'duplicate instance' "$t
$use
!\$fxx instantiate fun<f32,4> as RUN"
bad 'undefined template' "$use"
bad 'duplicate template' "$t
$t"
bad 'nested template' '!$fxx template x<type T>
!$fxx template y<real T>'
bad 'never instantiated' "$t"
bad 'unknown placeholder' "!\$fxx template fun<real T,int N>
@name @unknown
!\$fxx end
$use"
bad 'expected ,' "$t
!\$fxx instantiate fun<f32> as a"
bad 'unexpected text' "$t
$use; quit"
bad 'missing !$fxx end' '!$fxx template x<real T>'
bad 'reserved name' '!$fxx template x<real name>'
bad 'duplicate parameter' '!$fxx template x<real t, int T>'
bad 'unknown constraint' '!$fxx template x<any T>'
bad 'end without template' '!$fxx end'
bad 'unclosed' "!\$fxx template fun<real T,int N>
@name 'bad
!\$fxx end
$use"
echo 'PASS case, literals, comments, pass-through, 18 invalid inputs'
