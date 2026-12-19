! Single-owner reverse mode for FP32 batches. A matrix presented to F++
! as [batch,features] has contiguous features in either host layout.
module fpp_autodiff
  use iso_c_binding
  use iso_fortran_env, only: error_unit
  implicit none
  private
  integer,parameter :: sp=c_float, i64=c_int64_t
  integer,parameter :: input=0,parameter_node=1,mm=2,plus=3,relu=4,hadamard=5,hyperbolic=6,ce=7,mse=8
  integer,parameter :: sig=9,swish=10,transposed=11
  integer(i64),parameter :: max_nodes=65536
  type variable
    integer :: op=-1,n=0,m=0,a=0,b=0
    integer(i64) :: iterations=0
    logical :: active=.false.,needs=.false.,initialized=.false.,has_grad=.false.
    real(sp),allocatable :: x(:,:),g(:,:),velocity(:,:),second(:,:),aux(:,:)
  end type
  type(variable),allocatable,save,target :: tape(:)
  integer(i64),save :: epoch=0,budget=0,allocated_bytes=0,updates=0
  integer,save :: used=0,last_output=0,last_backward=0,opt=0
  integer(c_int8_t),allocatable,save :: examples(:,:)
  integer,allocatable,save :: classes(:),order(:)
  public :: ad_start,ad_close,ad_leaf,ad_set,ad_binary,ad_eval,ad_read,ad_backward,ad_step
  public :: ad_bind_data,ad_batch,ad_hits,ad_argmax,ad_snapshot,ad_counter
#ifdef FPP_USE_BLAS
  interface
    subroutine sgemm(ta,tb,m,n,k,alpha,a,lda,b,ldb,beta,c,ldc)
      character(1),intent(in)::ta,tb
      integer,intent(in)::m,n,k,lda,ldb,ldc
      real(4),intent(in)::alpha,beta,a(lda,*),b(ldb,*)
      real(4),intent(inout)::c(ldc,*)
    end subroutine
  end interface
#endif
contains
  subroutine abort_ad(reason)
    character(*),intent(in) :: reason
    write(error_unit,'(2a)') 'F++ autodiff ',reason
    flush(error_unit)
    stop 1,quiet=.true.
  end subroutine

  elemental logical function finite(x)
    real(sp),intent(in) :: x
    finite=ibits(transfer(x,0),23,8)/=255
  end function

  subroutine charge(bytes)
    integer(i64),intent(in) :: bytes
    if(bytes<0.or.bytes>budget-allocated_bytes)call abort_ad('memory budget')
    allocated_bytes=allocated_bytes+bytes
  end subroutine

  integer function index_of(handle) result(i)
    integer(i64),intent(in) :: handle
    if(.not.allocated(tape).or.handle<=epoch.or.handle>epoch+used)call abort_ad('stale handle')
    i=int(handle-epoch)
  end function

  integer(c_int) function ad_close() bind(c,name='fpp_ad_close')
    if(allocated(tape))deallocate(tape)
    if(allocated(examples))deallocate(examples,classes,order)
    used=0;last_output=0;last_backward=0;updates=0;allocated_bytes=0;budget=0;opt=0
    ad_close=0
  end function

  integer(c_int) function ad_start(count,bytes) bind(c,name='fpp_ad_start')
    integer(i64),value :: count,bytes
    integer rc
    rc=ad_close()
    if(count<1.or.count>max_nodes.or.bytes<1.or.bytes>17179869184_i64)call abort_ad('capacity')
    if(epoch>huge(epoch)-2*max_nodes)call abort_ad('generation limit')
    epoch=epoch+max_nodes
    budget=bytes
    allocate(tape(count),stat=rc)
    if(rc/=0)call abort_ad('tape allocation')
    ad_start=0
  end function

  integer(i64) function ad_counter(which) bind(c,name='fpp_ad_counter')
    integer(c_int),value :: which
    select case(which)
    case(0)
      ad_counter=updates
    case(1)
      ad_counter=allocated_bytes
    case(2)
      ad_counter=used
    case default
      call abort_ad('counter')
    end select
  end function

  integer function create(op,n,m,needs)result(i)
    integer,intent(in) :: op,n,m
    logical,intent(in) :: needs
    integer rc
    integer(i64) bytes
    if(.not.allocated(tape))call abort_ad('missing tape')
    if(used>=size(tape))call abort_ad('node capacity')
    if(min(n,m)<1.or.int(n,i64)*m>268435456_i64)call abort_ad('matrix size')
    bytes=4_i64*n*m
    call charge(bytes)
    used=used+1
    i=used
    associate(t=>tape(i))
      t%op=op;t%n=n;t%m=m;t%needs=needs
      allocate(t%x(m,n),stat=rc)
      if(rc/=0)call abort_ad('value allocation')
      if(needs)then
        call charge(bytes)
        allocate(t%g(m,n),stat=rc)
        if(rc/=0)call abort_ad('gradient allocation')
      end if
      if(op==parameter_node)then
        call charge(2*bytes)
        allocate(t%velocity(m,n),t%second(m,n),stat=rc)
        if(rc/=0)call abort_ad('optimizer allocation')
        t%x=0;t%velocity=0;t%second=0;t%initialized=.true.
      end if
    end associate
    last_output=0;last_backward=0
  end function

  integer(i64) function ad_leaf(rows,columns,trainable) bind(c,name='fpp_ad_leaf')
    integer(i64),value :: rows,columns
    integer(c_int),value :: trainable
    if(min(rows,columns)<1.or.max(rows,columns)>268435456)call abort_ad('leaf shape')
    if(trainable/=0.and.trainable/=1)call abort_ad('leaf role')
    ad_leaf=epoch+create(trainable,int(rows),int(columns),trainable==1)
  end function

  integer(c_int) function ad_set(key,rows,cols,values,num) bind(c,name='fpp_ad_set')
    integer(i64),value :: key,rows,cols
    integer(c_size_t),value :: num
    real(sp),intent(in) :: values(*)
    integer i,j,k
    i=index_of(key)
    associate(t=>tape(i))
      if(t%n/=rows.or.t%m/=cols)call abort_ad('assignment axes')
      if(t%op>parameter_node.or.num/=size(t%x))call abort_ad('assignment shape or target')
      if(t%op==parameter_node.and.updates/=0)call abort_ad('parameters already optimized')
      if(.not.all(finite(values(:num))))call abort_ad('nonfinite input')
      do j=1,t%n
        k=(j-1)*t%m
        t%x(:,j)=values(k+1:k+t%m)
      end do
      t%initialized=.true.
    end associate
    last_output=0;last_backward=0
    ad_set=0
  end function

  integer(i64) function ad_binary(op,left,right) bind(c,name='fpp_ad_op')
    integer(c_int),value :: op
    integer(i64),value :: left,right
    integer a,b,n,m,i,rc
    logical needs
    a=index_of(left)
    b=0
    if(right/=0)b=index_of(right)
    n=tape(a)%n;m=tape(a)%m;needs=tape(a)%needs
    if(b>0)needs=needs.or.tape(b)%needs
    select case(op)
    case(relu,hyperbolic,sig,swish,transposed)
      if(b/=0)call abort_ad('unary operation')
      if(op==transposed)then
        n=tape(a)%m;m=tape(a)%n
      end if
    case(mm,plus,hadamard,ce,mse)
      if(b==0)call abort_ad('missing second operand')
      select case(op)
      case(mm)
        if(m/=tape(b)%n)call abort_ad('product shape')
        m=tape(b)%m
      case(plus)
        if(m/=tape(b)%m.or.(tape(b)%n/=1.and.n/=tape(b)%n))call abort_ad('addition shape')
      case(hadamard,mse)
        if(n/=tape(b)%n.or.m/=tape(b)%m)call abort_ad('pointwise shape')
        if(op==mse)then
          m=1;n=1
        end if
      case(ce)
        if(tape(b)%op/=input.or.tape(b)%n/=n.or.tape(b)%m/=1.or.m<2)call abort_ad('class shape')
        m=1;n=1
      end select
    case default
      call abort_ad('unknown operation')
    end select
    i=create(op,n,m,needs)
    tape(i)%a=a;tape(i)%b=b
    if(op==ce.or.op==swish)then
      call charge(4_i64*tape(a)%n*tape(a)%m)
      allocate(tape(i)%aux(tape(a)%m,tape(a)%n),stat=rc)
      if(rc/=0)call abort_ad('activation scratch')
    end if
    ad_binary=epoch+i
  end function

  subroutine product(a,b,c,at,bt,accumulate)
    real(sp),contiguous,intent(in) :: a(:,:),b(:,:)
    real(sp),contiguous,intent(inout) :: c(:,:)
    logical,intent(in) :: at,bt,accumulate
#ifdef FPP_USE_BLAS
    call sgemm(merge('T','N',at),merge('T','N',bt),size(c,1),size(c,2),merge(size(a,1),size(a,2),at), &
         1.0_sp,a,size(a,1),b,size(b,1),merge(1.0_sp,0.0_sp,accumulate),c,size(c,1))
#else
    real(sp),allocatable :: r(:,:)
    if(at)then
      r=matmul(transpose(a),b)
    else if(bt)then
      r=matmul(a,transpose(b))
    else
      r=matmul(a,b)
    end if
    if(accumulate)then
      c=c+r
    else
      c=r
    end if
#endif
  end subroutine
#include "evaluate.inc"
#include "optimizer.inc"
#include "dataset.inc"
#include "checkpoint.inc"
end module
