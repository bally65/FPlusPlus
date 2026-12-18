program ordered
  use iso_c_binding
  use iso_fortran_env,only:int32
  implicit none
  include 'case.inc'
  interface
    subroutine fplus(x,y,z)bind(c)
      import
      real(rk),intent(in)::x(*),y(*)
      real(rk),intent(out)::z(*)
    end subroutine
  end interface
  real(rk)::x(n),y(n),z(2),acc,p
  integer i
  acc=0
  do i=1,n
    x(i)=real(mod(i*117,71)-36,rk)/77
    y(i)=real(mod(i*91,197)-92,rk)/171
    if(i<=3)x(i)=merge(2.0_rk**29,merge(0.5_rk,-2.0_rk**29,i==2),i==1)
    if(i<=3)y(i)=1
    p=x(i)*y(i)
    acc=acc+p
  end do
  if(avg)acc=acc/n
  z=-939
  call fplus(x,y,z)
  if(any(transfer(z(1),0_int32,rk/4)/=transfer(acc,0_int32,rk/4)).or.z(2)/=-939)error stop 'order or overrun'
  print *, 'PASS',rk,n,avg
end program
