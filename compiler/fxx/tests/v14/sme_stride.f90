! Explicit leading dimensions, guards, accumulation, and rejected calls.
program check_stride
  use iso_c_binding
  implicit none
  integer,parameter::m=64,k=48,n=96,la=55,lb=137,lc=115
  interface
    integer(c_int) function f(x,y,z,lda,ldb,ldc,update)bind(c,name='fplus')
      import c_int,c_float
      real(c_float),intent(in)::x(*),y(*)
      real(c_float),intent(inout)::z(*)
      integer(c_int),value::lda,ldb,ldc,update
    end function
  end interface
  real(c_float)::x(la,m),y(lb,k),z(lc,m),expected(lc,m),orig(lc,m)
  integer i,j,p,rc
  x=-3333;y=-4444;z=-5555
  do i=1,m
    do j=1,k
      x(j,i)=(mod(31*j+17*i,37)-18)/8.0_c_float
    end do
  end do
  do i=1,k
    do j=1,n
      y(j,i)=(mod(17*j+19*i,29)-14)/16.0_c_float
    end do
  end do
  expected=z
  do i=1,m
    do j=1,n
      expected(j,i)=0
      do p=1,k
        expected(j,i)=expected(j,i)+x(p,i)*y(j,p)
      end do
    end do
  end do
  rc=f(x,y,z,la,lb,lc,0)
  if(rc/=0.or.any(z/=expected))error stop 'strided replace or guard'
  rc=f(x,y,z,la,lb,lc,1)
  expected(:n,:)=2*expected(:n,:)
  if(rc/=0.or.any(z/=expected))error stop 'strided accumulation or guard'
  orig=z
  if(f(x,y,z,k-1,lb,lc,0)==0)error stop 'short left stride accepted'
  if(f(x,y,z,la,n-1,lc,0)==0)error stop 'short right stride accepted'
  if(f(x,y,z,la,lb,n-1,0)==0)error stop 'short output stride accepted'
  if(f(x,y,z,la,lb,lc,2)==0)error stop 'invalid update mode'
  if(any(z/=orig))error stop 'invalid call changed the output'
  print '(a)','PASS SME padded rows, update, guards and invalid dimensions'
end program
