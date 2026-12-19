! Optional precision experiment for the fixed finite domains of run.py.
! No lookup table. Requires IEEE binary128 intrinsics on the Fortran host.
module wide_math
  use iso_c_binding, only: c_int32_t, c_int64_t, c_float, c_double
  use iso_fortran_env, only: q => real128
  use ieee_arithmetic, only: ieee_quiet_nan, ieee_value, ieee_is_finite
  implicit none
  private
  public :: fpp_wide_math, fpp_near_midpoint
contains
  ! Flag results near a binary32 rounding boundary, with a heuristic
  ! margin of 64 binary64 spacings. This is a finite-input experiment.
  pure integer(c_int32_t) function fpp_near_midpoint(x) bind(c)
    real(c_double), value :: x
    real(c_double) :: r, adjacent, midpoint
    real(c_float) :: a, direction
    integer(c_int64_t) :: low
    logical, parameter :: standard_layout = storage_size(x)==64 .and. radix(x)==2 .and. digits(x)==53 &
                                      .and. storage_size(a)==32 .and. radix(a)==2 .and. digits(a)==24
    fpp_near_midpoint = 1
    if (.not.ieee_is_finite(x)) return
    if (abs(x) >= real(huge(1.0_c_float), c_double)) return
    ! Normal IEEE binary32 outputs discard 52 - 23 = 29 fraction bits.
    ! Exactly half a step has bit 28 set, with all lower bits zero.
    if (standard_layout .and. abs(x) >= real(tiny(1.0_c_float),c_double)) then
      low = ibits(transfer(x,0_c_int64_t),0,29)
      if (abs(low-2_c_int64_t**28) > 64_c_int64_t) fpp_near_midpoint = 0
      return
    end if
    ! Subnormals have constant spacing and need an explicit neighbor.
    a = real(x, c_float)
    r = real(a, c_double)
    direction = merge(1.0_c_float, -1.0_c_float, x >= r)
    adjacent = real(nearest(a, direction), c_double)
    midpoint = (r + adjacent) * 0.5_c_double
    if (abs(x-midpoint) > 64.0_c_double*spacing(midpoint)) fpp_near_midpoint = 0
  end function

  pure real(q) function log_one_plus(x)
    real(q), intent(in) :: x
    real(q) :: y
    y = 1.0_q + x
    if (y == 1.0_q) then
      log_one_plus = x
    else
      log_one_plus = log(y) * (x / (y - 1.0_q))
    end if
  end function

  pure real(c_float) function fpp_wide_math(op, a) bind(c)
    integer(c_int32_t), value :: op
    real(c_float), value :: a
    real(q) :: x, y
    x = real(a, q)
    select case (op)
    case (1)
      y = exp(x * log(2.0_q))
    case (2)
      y = log(x)
    case (3)
      y = log10(x)
    case (4)
      y = log_one_plus(x)
    case (5)
      y = sinh(x)
    case (6)
      y = asinh(x)
    case (7)
      y = acosh(x)
    case (8)
      y = acos(x)
    case (9)
      y = atan(x)
    case default
      y = ieee_value(0.0_q, ieee_quiet_nan)
    end select
    fpp_wide_math = real(y, c_float)
  end function
end module
