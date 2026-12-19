! Portable Fortran kernels used by F++ through the checked tensor output ABI.
! The buffers are borrowed only for one call. All dimensions are validated
! before the first subscript. C_SIZE_T counts elements, never bytes.
module fpp_science
  use iso_c_binding
  use ieee_arithmetic, only: ieee_is_finite
  implicit none
  private
  public :: residual
  public :: spmv, ldlt, cg, lu, verlet
  integer,parameter :: dp=c_double
  integer(c_int),parameter :: invalid_shape=1,invalid_input=2,no_memory=3,bad_pivot=4,no_convergence=5
contains
  include 'band.inc'
  include 'residual.inc'
  include 'solve.inc'
  include 'verlet.inc'
end module
