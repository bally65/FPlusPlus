! Caller-allocated tensor outputs. Return 0 for success, any other C int
! for a native error. The counts represent elements of the declared kind.
module native_examples
  use iso_c_binding
  implicit none
contains
  integer(c_int) function affine(x,n,a,b,y,ny)bind(c,name="scale_and_shift")result(rc)
    integer(c_size_t),value::n,ny
    real(c_double),intent(in)::x(*)
    real(c_double),value::a,b
    real(c_double),intent(inout)::y(*)
    rc=71
    if(n/=ny)return
    y(:n)=a*x(:n)+b
    rc=0
  end function

  integer(c_int) function head(n,x,size,y,m)bind(c,name="copy_prefix")result(rc)
    integer(c_int),value::n
    integer(c_size_t),value::size,m
    real(c_float),intent(in)::x(*)
    real(c_float),intent(inout)::y(*)
    rc=72
    if(m/=size.or.n<0.or.n>size)return
    y(1:n)=x(1:n)
    rc=0
  end function
end module
