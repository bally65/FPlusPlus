! Check the explicit SME object against direct products in FP64. Guards detect
! writes just outside the output. The first dataset is exactly representable.
program check_sme
  use iso_fortran_env,only:int32,int64,real32,real64
  use ieee_arithmetic
  implicit none
  integer,parameter::sp=real32,dp=real64
  interface
    subroutine kernel(x,y,z)bind(c,name='fplus')
      import sp
      real(sp),intent(in)::x(*),y(*)
      real(sp),intent(out)::z(*)
    end subroutine
  end interface
  integer m,k,n,trans,i,j,h,t,r,ia,ib,at,mismatches
  integer(int64)seed
  real(sp),allocatable::a(:),b(:),dest(:),x(:)
  logical before(5),after(5)
  real(sp)sum32
  real(dp)sum64,bound,factor,largest,error,radius
  character(32)arg
  call get_command_argument(1,arg);read(arg,*)m
  call get_command_argument(2,arg);read(arg,*)k
  call get_command_argument(3,arg);read(arg,*)n
  call get_command_argument(4,arg);read(arg,*)trans
  allocate(a(m*k),b(k*n),dest(-31:m*n+32),x(m*k))
  do t=1,2
    seed=473291+101*t
    do i=1,size(a)
      a(i)=nextvalue(t)
    end do
    do i=1,size(b)
      b(i)=nextvalue(t)
    end do
    if(trans==1)then
      do i=0,m-1
        do j=0,k-1
          x(j*m+i+1)=a(i*k+j+1)
        end do
      end do
    else
      x=a
    end if
    dest=-1960
    call ieee_set_flag(ieee_all,.false.)
    call ieee_set_flag(ieee_inexact,t==2)
    call ieee_get_flag(ieee_all,before)
    call kernel(x,b,dest(1))
    call ieee_get_flag(ieee_all,after)
    if(any(before.neqv.after))error stop 'SME changed caller status flags'
    if(any(dest(:0)/=-1960).or.any(dest(m*n+1:)/=-1960))error stop 'SME guard overwrite'
    if(.not.all(ieee_is_finite(dest(1:m*n))))error stop 'nonfinite SME output'
    mismatches=0;largest=0
    factor=k*epsilon(1._sp)/2.0_dp
    if(factor>=1)error stop 'reference depth'
    factor=factor/(1-factor)
    do i=0,m-1
      do j=1,n
        sum32=0;sum64=0;radius=0
        do h=0,k-1
          ia=i*k+h+1;ib=h*n+j
          sum32=sum32+a(ia)*b(ib)
          sum64=sum64+real(a(ia),dp)*real(b(ib),dp)
          radius=radius+abs(real(a(ia),dp)*real(b(ib),dp))
        end do
        at=i*n+j
        if(transfer(sum32,0_int32)/=transfer(dest(at),0_int32))mismatches=mismatches+1
        error=abs(real(dest(at),dp)-sum64);largest=max(largest,error)
        bound=(factor+4*k*epsilon(1._dp))*radius
        if(error>bound)then
          print *,m,k,n,trans,i,j,dest(at),sum64,error,bound
          error stop 'SME error envelope'
        end if
      end do
    end do
    if(t==1.and.mismatches/=0)error stop 'inexact dyadic product'
    print '(6(i0,","),es15.7e3)',m,k,n,trans,t,mismatches,largest
  end do
contains
  function nextvalue(mode)result(v)
    integer,intent(in)::mode
    real(sp)v
    seed=mod(seed*48271_int64,2147483647_int64)
    if(mode==1)then
      v=real(mod(seed,31_int64)-15,sp)/16
    else
      v=real(mod(seed,20001_int64)-10000,sp)/9991
    end if
  end function
end program
