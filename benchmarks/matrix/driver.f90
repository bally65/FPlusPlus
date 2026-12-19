! FP32 square comparison. Candidate functions take row-major C ABI buffers.
! In these Fortran arrays the first index is the contiguous column coordinate.
program square
  use iso_c_binding
  use iso_fortran_env, only:int32,int64,error_unit
  use ieee_arithmetic
  implicit none
  integer,parameter::sp=c_float,dp=c_double
  include 'matrix_size.inc'
  interface
    subroutine kernel(a,b,c)bind(c)
      import c_ptr
      type(c_ptr),value::a,b,c
    end subroutine
    integer(c_int) function sme_block(x,y,z,lda,ldb,ldc,acc)bind(c,name='sme_block')
      import c_int,c_float
      real(c_float),intent(in)::x(*),y(*)
      real(c_float),intent(inout)::z(*)
      integer(c_int),value::lda,ldb,ldc,acc
    end function
    subroutine sgemm(layout,ta,tb,m,n,k,alpha,a,lda,b,ldb,beta,c,ldc)bind(c,name='cblas_sgemm')
      import c_int,c_float
      integer(c_int),value::layout,ta,tb,m,n,k,lda,ldb,ldc
      real(c_float),value::alpha,beta
      real(c_float),intent(in)::a(*),b(*)
      real(c_float),intent(inout)::c(*)
    end subroutine
  end interface
  procedure(kernel),bind(c)::standard,seven_s,seven_w,tile,prepacked,clang_tile,gcc_tile,scaled_s,scaled_w
  real(sp),allocatable,target::a(:,:),b(:,:),c(:,:),at(:,:)
  real(sp),allocatable::ref(:,:),apple(:,:),s1(:,:),s2(:,:),p(:,:)
  integer(int64)seed,start,finish,rate,pack_elapsed
  character(20)raw
  integer trial,i,j,k,method,count_tests,rep,t,rnd
  real(dp)total,elapsed
  integer,parameter::matrix_methods(6)=[6,8,9,10,13,14]
  character(16),parameter::names(14)=[character(16)::'FPP-ordered','FPP-Strassen','FPP-Winograd','Clang-tile', &
     'GCC-tile','FPP-SME','SME-inputT','Accelerate','Apple-Strassen','Apple-Winograd', &
     'FPP-scaled-S','FPP-scaled-W','SME-Strassen','SME-Winograd']
  call get_command_argument(1,raw)
  read(raw,*)trial
  call get_command_argument(2,raw)
  if(trial<1)error stop 'positive trial'
  allocate(a(n,n),b(n,n),c(n,n),ref(n,n),at(n,n),s1(n/2,n/2),s2(n/2,n/2),p(n/2,n/2))
  seed=10703+trial*1223
  call system_clock(count_rate=rate)
  call fpflags('begin')
  call data(0)
  call system_clock(start)
  call prepare()
  call system_clock(finish)
  pack_elapsed=finish-start
  call fpflags('input')
  call multiply(8)
  call fpflags('reference')
  ref=c
  call exact_projection()
  call fpflags('projection')
  if(trim(raw)=='check')then
    call errors(1)
    call errors(2)
    stop
  end if
  count_tests=merge(size(matrix_methods),merge(12,5,full),sme7)
  do rnd=0,merge(3,1,n<=1024)
    do j=1,count_tests
      method=1+mod(trial+rnd+j-2,count_tests)
      if(sme7)then
        method=matrix_methods(method)
      else if(.not.full)then
        method=method+5
      end if
      rep=1
      if(rnd>0)then
        total=merge(1.2e8_dp,1.2e9_dp,method<=5.or.(method>10.and.method<13))
        rep=min(4096,max(1,int(total/real(n,dp)**3)))
      end if
      c=-100000
      call system_clock(start)
      do t=1,rep
        call multiply(method)
      end do
      call system_clock(finish)
      elapsed=real(finish-start,dp)*1.e6_dp/real(rate,dp)/rep
      do k=1,n
        do i=1,n
          if(transfer(c(i,k),0_int32)/=transfer(ref(i,k),0_int32))then
            write(error_unit,*)'mismatch',trial,n,method,i,k,c(i,k),ref(i,k)
            error stop 'dyadic product'
          end if
        end do
      end do
      print '(i0,",",i0,",",a,",",i0,",",i0,",",f0.6,",",f0.3,",",i0)', &
        n,trial,trim(names(method)),rnd,rep,elapsed,pack_elapsed*1.e6_dp/real(rate,dp),int(n,int64)*n
    end do
  end do
contains
  subroutine fpflags(when)
    character(*),intent(in)::when
    logical bad(4)
    call ieee_get_flag([ieee_invalid,ieee_divide_by_zero,ieee_overflow,ieee_underflow],bad)
    if(any(bad))write(error_unit,*)'FP flags ',when,' invalid, zero, overflow, underflow ',bad
    call ieee_set_flag(ieee_all,.false.)
  end subroutine
  real(sp) function fraction(mode)result(v)
    integer,intent(in)::mode
    seed=mod(seed*48271_int64,2147483647_int64)
    if(mode==0)then
      v=real(mod(seed,15_int64)-7,sp)/8
    else
      v=real(mod(seed,20001_int64)-10000,sp)/9991
    end if
  end function
  subroutine data(mode)
    integer,intent(in)::mode
    integer i,j
    do j=1,n
      do i=1,n
        a(i,j)=fraction(mode);b(i,j)=fraction(mode)
        if(mode==2)then
          a(i,j)=scale(a(i,j),merge(12,-12,i<=n/2))
          b(i,j)=scale(b(i,j),merge(-12,12,j<=n/2))
        end if
      end do
    end do
  end subroutine
  subroutine prepare()
    integer i,j,ii,jj
    do jj=1,n,32
      do ii=1,n,32
        do j=jj,min(n,jj+31)
          do i=ii,min(n,ii+31)
            at(j,i)=a(i,j)
          end do
        end do
      end do
    end do
  end subroutine
  subroutine exact_projection()
    ! Independent O(n^2) tests for the initial reference. Intermediates are
    ! exact dyadic values in double precision at every tested size.
    real(dp)u(n),v(n),lhs,rhs
    integer i,j,l
    do l=1,3
      do j=1,n
        seed=mod(seed*48271_int64,2147483647_int64)
        u(j)=merge(1._dp,-1._dp,btest(seed,7))
      end do
      do i=1,n
        v(i)=dot_product(real(b(:,i),dp),u)
      end do
      do i=1,n
        lhs=dot_product(real(ref(:,i),dp),u)
        rhs=dot_product(real(a(:,i),dp),v)
        if(lhs/=rhs)error stop 'reference projection'
      end do
    end do
  end subroutine
  subroutine multiply(which)
    integer,intent(in)::which
    select case(which)
    case(1);call standard(c_loc(a),c_loc(b),c_loc(c))
    case(2);call seven_s(c_loc(a),c_loc(b),c_loc(c))
    case(3);call seven_w(c_loc(a),c_loc(b),c_loc(c))
    case(4);call clang_tile(c_loc(a),c_loc(b),c_loc(c))
    case(5);call gcc_tile(c_loc(a),c_loc(b),c_loc(c))
    case(6);call tile(c_loc(a),c_loc(b),c_loc(c))
    case(7);call prepacked(c_loc(at),c_loc(b),c_loc(c))
    case(8);call blas(n,n,n,b,n,a,n,c,n,.false.)
    case(11);call scaled_s(c_loc(a),c_loc(b),c_loc(c))
    case(12);call scaled_w(c_loc(a),c_loc(b),c_loc(c))
    case(13,14);call rank7(n,n,n,b,a,c,which-12,sme_leaf,s1,s2,p)
    case(9,10);call rank7(n,n,n,b,a,c,which-8,blas,s1,s2,p)
    end select
  end subroutine
  subroutine sme_leaf(m,k,n,a,lda,b,ldb,c,ldc,update)
    integer,intent(in)::m,k,n,lda,ldb,ldc
    real(sp),intent(in)::a(lda,*),b(ldb,*)
    real(sp),intent(inout)::c(ldc,*)
    logical,intent(in)::update
    if(sme7)then
      if(sme_block(b,a,c,ldb,lda,ldc,merge(1,0,update))/=0)error stop 'SME leading dimensions'
    else
      error stop 'SME leaf unavailable'
    end if
  end subroutine
  subroutine blas(m,k,n,a,lda,b,ldb,c,ldc,update)
    integer,intent(in)::m,k,n,lda,ldb,ldc
    real(sp),intent(in)::a(lda,*),b(ldb,*)
    real(sp),intent(inout)::c(ldc,*)
    logical,intent(in)::update
    call sgemm(102,111,111,m,n,k,1._sp,a,lda,b,ldb,merge(1._sp,0._sp,update),c,ldc)
  end subroutine
  subroutine rank7(m,k,n,a,b,c,variant,leaf,x,y,p)
    integer,parameter::wp=sp
    include 'seven.inc'
  end subroutine
  subroutine errors(mode)
    integer,intent(in)::mode
    integer i,j,k,method,first,step,diffs,cells,vs_apple
    real(dp)largest,normalized,ss,refss,u,v,err,radius
    call data(mode);call prepare();call fpflags('errors input')
    if(.not.allocated(apple))allocate(apple(n,n))
    call multiply(8);apple=c;call fpflags('Accelerate reference')
    first=merge(1,6,full.and..not.sme7)
    call multiply(first);ref=c;call fpflags('errors ordered')
    ! Full FP64 reference through n=256; larger cases use regularly spaced
    ! entries. All n*n outputs still participate in the FP32 mismatch count.
    step=max(1,n/48)
    if(n<=256)step=1
    do method=first,merge(14,merge(12,10,full),sme7)
      if(sme7.and..not.any(matrix_methods==method))cycle
      call multiply(method)
      call fpflags(trim(names(method)))
      if(.not.all(ieee_is_finite(c)))error stop 'unexpected nonfinite'
      diffs=0;vs_apple=0;cells=0;largest=0;normalized=0;ss=0;refss=0
      do j=1,n
        do i=1,n
          if(transfer(c(i,j),0_int32)/=transfer(ref(i,j),0_int32))diffs=diffs+1
          if(transfer(c(i,j),0_int32)/=transfer(apple(i,j),0_int32))vs_apple=vs_apple+1
        end do
      end do
      do j=1,n,step
        do i=1,n,step
          v=0;radius=0
          do k=1,n
            u=real(a(k,j),dp)*real(b(i,k),dp)
            v=v+u;radius=radius+abs(u)
          end do
          err=abs(real(c(i,j),dp)-v)
          cells=cells+1;largest=max(largest,err)
          normalized=max(normalized,err/max(radius,tiny(1._dp)))
          ss=ss+err**2;refss=refss+v**2
        end do
      end do
      print '(2(i0,","),a,",",4(i0,","),2(es13.5e3,","),es13.5e3)', &
         n,mode,trim(names(method)),first,diffs,vs_apple,cells,largest,normalized,sqrt(ss/max(refss,tiny(1._dp)))
      call fpflags('error analysis')
    end do
  end subroutine
end program
