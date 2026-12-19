! Explicitly hand-unrolled, unchecked C ABI comparison, same FP64 input.
! The benchmark uses only exactly representable half-integers and exact sums.
function manual_affine(x,n,b) result(y) bind(c)
  use iso_c_binding
  implicit none
  real(c_double),intent(in)::x(*)
  integer(c_size_t),value::n
  real(c_double),value::b
  real(c_double) y,s(8)
  integer(c_size_t) i
  s=0
  do i=1,n-7,8
    s=s+(0.5_c_double*x(i:i+7)+b)
  end do
  y=sum(s)
  do while(i<=n)
    y=y+(0.5_c_double*x(i)+b)
    i=i+1
  end do
end function
