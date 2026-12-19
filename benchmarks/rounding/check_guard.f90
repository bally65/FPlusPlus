! Validate the fast normal-case test against explicit adjacent binary32 values.
program check_guard
  use iso_c_binding, only: f => c_float, d => c_double
  use ieee_arithmetic, only: ieee_value, ieee_quiet_nan, ieee_positive_inf
  use wide_math, only: fpp_near_midpoint
  implicit none
  integer :: k, n
  real(f) :: a
  n=0
  call test_pair(0.0_f)
  call test_pair(nearest(0.0_f,1.0_f))
  call test_pair(nearest(tiny(1.0_f),-1.0_f))
  do k=minexponent(1.0_f)-1,maxexponent(1.0_f)-1
    a=scale(1.0_f,k)
    call test_pair(a)
    call test_pair(nearest(a,1.0_f))
    call test_pair(nearest(a,-1.0_f))
  end do
  call test_pair(nearest(huge(1.0_f),-1.0_f))
  call expect(0.0_d,0)
  call expect(1.0_d,0)
  call expect(-1.0_d,0)
  call expect(real(huge(1.0_f),d),1)
  call expect(ieee_value(0.0_d,ieee_positive_inf),1)
  call expect(ieee_value(0.0_d,ieee_quiet_nan),1)
  print '(a,i0,a)',"PASS ",n," guard controls"
contains
  subroutine test_pair(lower)
    real(f),intent(in)::lower
    real(d)::mid, sample
    integer::i
    mid=(real(lower,d)+real(nearest(lower,1.0_f),d))*0.5_d
    do i=-65,65
      sample=mid+real(i,d)*spacing(mid)
      call expect(sample,merge(1,0,abs(i)<=64))
      call expect(-sample,merge(1,0,abs(i)<=64))
    end do
  end subroutine

  subroutine expect(x,expected)
    real(d),intent(in)::x
    integer,intent(in)::expected
    if(fpp_near_midpoint(x)/=expected)then
      print *,x,expected,fpp_near_midpoint(x)
      error stop "guard decision"
    end if
    n=n+1
  end subroutine
end program
