! For GNU packages that ship ISO_C_BINDING but omit ieee_arithmetic.mod.
! The public numerical ABI requires IEEE binary64 in a C double.
module fpp_science
  use iso_c_binding
  implicit none
  private
  public :: residual
  public :: spmv,ldlt,cg,lu,verlet
  integer,parameter :: dp=c_double
  integer(c_int),parameter :: invalid_shape=1,invalid_input=2,no_memory=3,bad_pivot=4,no_convergence=5
contains
  elemental logical function ieee_is_finite(x)result(ok)
    real(dp),intent(in)::x
    ok=ibits(transfer(x,0_c_int64_t),52,11)/=2047
  end function
  include 'band.inc'
  include 'residual.inc'
  include 'solve.inc'
  include 'verlet.inc'
end module
