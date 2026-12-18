subroutine hand32(n,x,y,z) bind(c)
  use iso_c_binding
  implicit none
  integer(c_int),value :: n
  real(c_float),intent(in) :: x(128,n),y(128)
  real(c_float),intent(out) :: z(n)
  real(c_float) :: s
  integer :: row,j
  do row=1,n
    s=0
    do j=1,128
      s=s+x(j,row)*y(j)
    end do
    z(row)=s
  end do
end subroutine

subroutine hand64(n,x,y,z) bind(c)
  use iso_c_binding
  implicit none
  integer(c_int),value :: n
  real(c_double),intent(in) :: x(128,n),y(128)
  real(c_double),intent(out) :: z(n)
  real(c_double) :: s
  integer :: row,j
  do row=1,n
    s=0
    do j=1,128
      s=s+x(j,row)*y(j)
    end do
    z(row)=s
  end do
end subroutine
