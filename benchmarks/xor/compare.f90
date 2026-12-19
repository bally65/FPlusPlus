! A is XOR-circulant. B is an arbitrary dense panel. The leading Fortran
! subscript is the contiguous column index of each row-major operand.
program compare
  use iso_c_binding
  use iso_fortran_env, only:int64, real64
  use ieee_arithmetic, only:ieee_is_finite
  implicit none
  interface
    subroutine dgemm(layout,ta,tb,m,n,k,alpha,a,lda,b,ldb,beta,c,ldc)bind(c,name='cblas_dgemm')
      import c_int,c_double
      integer(c_int),value::layout,ta,tb,m,n,k,lda,ldb,ldc
      real(c_double),value::alpha,beta
      real(c_double),intent(in)::a(*),b(*)
      real(c_double),intent(inout)::c(*)
    end subroutine
    subroutine dgemv(layout,ta,m,n,alpha,a,lda,x,incx,beta,y,incy)bind(c,name='cblas_dgemv')
      import c_int,c_double
      integer(c_int),value::layout,ta,m,n,lda,incx,incy
      real(c_double),value::alpha,beta
      real(c_double),intent(in)::a(*),x(*)
      real(c_double),intent(inout)::y(*)
    end subroutine
    subroutine kernel(x,y,z)bind(c)
      import c_double
      real(c_double),intent(in)::x(*),y(*)
      real(c_double),intent(out)::z(*)
    end subroutine
  end interface
  procedure(kernel),bind(c,name="gnu_xor")::gnu_xor
  procedure(kernel),bind(c,name="llvm_xor")::llvm_xor
  procedure(kernel),bind(c,name="guarded_xor")::guarded_xor
  include 'size.inc'
  real(real64),allocatable::a(:,:),b(:,:),z(:,:),ref(:,:),first(:)
  integer(int64) state,t0,t1,frequency
  integer i,j,p,h,nmethods,reps,trial,method,mode
  real(real64) elapsed,err,rel,guard
  integer(int64) wrong
  character(32) arg
  character(18),parameter::label(5)=[character(18)::'Accelerate','FPP-GNU','FPP-LLVM','FPP-check+GNU','FPP-certified']
  call get_command_argument(1,arg)
  read(arg,*)trial
  state=57347_int64+trial*101
  allocate(a(0:n-1,0:n-1),b(0:cols-1,0:n-1),z(0:cols-1,0:n-1),ref(0:cols-1,0:n-1),first(0:n-1))
  guard=0
  do mode=1,2
    do i=0,n-1
      first(i)=draw()
      do j=0,cols-1
        b(j,i)=draw()
      end do
    end do
    do i=0,n-1
      do j=0,n-1
        a(j,i)=first(ieor(i,j))
      end do
    end do
    if(.not.matches(a))error stop "generator mismatch"
    a(n-1,n-1)=first(0)+1
    if(matches(a))error stop "near-match accepted"
    a(n-1,n-1)=first(0)
    call vendor(ref)
    nmethods=merge(5,4,mode==1)
    do p=1,nmethods
      method=1+mod(p-1+trial,nmethods)
      if(mod(trial/nmethods,2)==1)method=nmethods+1-method
      call multiply(method)
      if(.not.all(ieee_is_finite(z)))error stop "nonfinite"
      wrong=0
      do i=0,n-1
        do j=0,cols-1
          if(transfer(z(j,i),0_int64)/=transfer(ref(j,i),0_int64))wrong=wrong+1
        end do
      end do
      err=maxval(abs(z-ref))
      rel=err/max(1.0_real64,maxval(abs(ref)))
      if(mode==1.and.err/=0)error stop "exact mismatch"
      if(rel>2.0e-12_real64)error stop "accuracy"
      reps=max(1,min(8192,int(5.0e9_real64/n/n/cols)))
      if(method>1)reps=max(1,min(4096,int(2.0e6_real64/n/cols)))
      if(cols<64.and.n>=1024.and.(method>=4.or.method==1))reps=min(3,reps)
      call system_clock(t0,frequency)
      do h=1,reps
        call multiply(method)
        guard=guard+z(mod(h,cols),mod(h,n))
      end do
      call system_clock(t1)
      elapsed=real(t1-t0,real64)*1.e6_real64/frequency/reps
      if(any(.not.ieee_is_finite(z)).or.maxval(abs(z-ref))>err)error stop "unstable result"
      print '(i0,3(",",i0),",",a,",",i0,",",f0.6,2(",",i0),3(",",es25.16e3))', &
        n,cols,trial,mode,trim(label(method)),reps,elapsed,n*cols,wrong,err,rel,guard
    end do
  end do
contains
  function draw()result(t)
    real(real64) t
    state=mod(48271_int64*state,2147483647_int64)
    if(mode==1)then
      t=real(mod(state,255_int64)-127,real64)/128
    else
      t=real(state,real64)/1073741823.5_real64-1
    end if
  end function
  logical function matches(d)
    real(real64),intent(in)::d(0:,0:)
    integer r,c
    matches=.false.
    do r=1,n-1
      do c=0,n-1
        if(transfer(d(c,r),0_int64)/=transfer(d(ieor(r,c),0),0_int64))return
      end do
    end do
    matches=.true.
  end function
  subroutine vendor(c)
    real(real64),intent(out)::c(0:,0:)
    if(cols==1)then
      call dgemv(101,111,n,n,1.0_real64,a,n,b,1,0.0_real64,c,1)
    else
      call dgemm(101,111,111,n,cols,n,1.0_real64,a,n,b,cols,0.0_real64,c,cols)
    end if
  end subroutine
  subroutine multiply(method_id)
    integer,intent(in)::method_id
    select case(method_id)
    case(1)
      call vendor(z)
    case(2)
      call gnu_xor(first,b,z)
    case(3)
      call llvm_xor(first,b,z)
    case(4)
      if(.not.matches(a))error stop 'unstructured input'
      call gnu_xor(a(:,0),b,z)
    case(5)
      call guarded_xor(a,b,z)
    end select
  end subroutine
end program
