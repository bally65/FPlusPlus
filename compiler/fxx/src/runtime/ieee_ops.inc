! @ is the real kind, supplied by the F++ emitter.
subroutine fpp_observe@(op,a,b,c,mode,value,flags,line)
  use, intrinsic :: ieee_arithmetic
  use, intrinsic :: ieee_exceptions
  implicit none
  integer(4),intent(in) :: op,mode
  integer,intent(in) :: line
  real(@),intent(in) :: a,b,c
  real(@),intent(out) :: value
  integer(4),intent(out) :: flags
  type(ieee_flag_type),parameter :: mask(5)=[ieee_invalid,ieee_divide_by_zero,ieee_overflow,ieee_underflow,ieee_inexact]
  type(ieee_round_type) :: saved,requested
  logical :: current(5),halt(5),seen(5),gradual,control
  real(@),volatile :: x,y,z,r
  real(4),volatile :: rounded
  integer i
  if(op<1.or.op>7)call fpp_error("unknown IEEE operation",line)
  select case(mode)
  case(0)
    requested=ieee_nearest
  case(1)
    requested=ieee_down
  case(2)
    requested=ieee_up
  case(3)
    requested=ieee_to_zero
  case default
    call fpp_error("unknown IEEE rounding mode",line)
  end select
  if(.not.ieee_support_rounding(requested,a))call fpp_error("unsupported IEEE rounding mode",line)
  control=ieee_support_underflow_control(a)
  call ieee_get_flag(mask,current)
  call ieee_get_halting_mode(mask,halt)
  call ieee_get_rounding_mode(saved)
  if(control)call ieee_get_underflow_mode(gradual)
  ! The native F++ driver uses nontrapping arithmetic. Keep the caller's
  ! trap policy unchanged. An embedding that enables traps must opt out.
  if(any(halt))call fpp_error("IEEE probe requires nontrapping exceptions",line)
  call ieee_set_rounding_mode(requested)
  if(control)call ieee_set_underflow_mode(.true.)
  call ieee_set_flag(mask,.false.)
  x=a;y=b;z=c
  select case(op)
  case(1)
    r=x+y
  case(2)
    r=x-y
  case(3)
    r=x*y
  case(4)
    r=x/y
  case(5)
    r=ieee_fma(x,y,z)
  case(6)
    r=sqrt(x)
  case(7)
    rounded=real(x,4)
    r=real(rounded,@)
  end select
  value=r
  call ieee_get_flag(mask,seen)
  call ieee_set_flag(mask,current)
  call ieee_set_rounding_mode(saved)
  if(control)call ieee_set_underflow_mode(gradual)
  flags=0
  do i=1,size(mask)
    if(seen(i))flags=ibset(flags,i-1)
  end do
end subroutine
