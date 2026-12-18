module hybrid
  use iso_fortran_env,only:int32,int64,error_unit
  use iso_c_binding
  use omp_lib
  use devices
  implicit none
  include 'config.inc'
  real(c_float),protected::weights(n,k)
  interface
    subroutine fpp_cpu(a,b,y)bind(c)
      import
      real(c_float),intent(in)::a(*),b(*)
      real(c_float),intent(out)::y(*)
    end subroutine
    subroutine fpp_full(a,b,y)bind(c)
      import
      real(c_float),intent(in)::a(*),b(*)
      real(c_float),intent(out)::y(*)
    end subroutine
    subroutine callback(a,b,y)bind(c)
      import
      real(c_float),intent(in)::a(*),b(*)
      real(c_float),intent(out)::y(*)
    end subroutine
  end interface
contains
  subroutine readraw(file,x)
    character(*),intent(in)::file
    real(c_float),intent(out)::x(:,:)
    integer(int64)::bytes
    integer::u
    open(newunit=u,file=file,status='old',form='unformatted',action='read',access='stream')
    inquire(unit=u,size=bytes)
    if(bytes/=size(x,kind=int64)*4)error stop 'wrong binary size'
    read(u)x
    close(u)
  end subroutine
  logical function exact(x)
    real(c_float),intent(in)::x(:,:)
    integer::i,j,b,errors
    ! Test the bit pattern, including negative zero. Reject infinities, NaNs and subnormals.
    errors=0
    do j=1,size(x,2)
      !$omp simd reduction(+:errors)
      do i=1,size(x,1)
        b=iand(transfer(x(i,j),0_int32),int(z'7fffffff'))
        errors=errors+merge(0,1,b==0.or.b==int(z'3f800000'))
      end do
    end do
    exact=errors==0
  end function
  subroutine init(dir)
    character(*),intent(in)::dir
    call readraw(dir//'/weights.bin',weights)
    if(.not.exact(weights))error stop 'expected ternary weights'
    call omp_set_dynamic(.false.)
    call setup_devices(dir,weights,m,na)
  end subroutine
  subroutine predict(x,y,method,split)
    real(c_float),intent(in)::x(k,m)
    real(c_float),intent(out)::y(n,m)
    procedure(callback)::method
    logical,intent(out)::split
    logical valid(3)
    integer,parameter::last=nc+ng
    ! Disjoint row ranges of a single GEMM. Implicit barrier before returning y.
    !$omp parallel num_threads(3) default(shared)
    if(omp_get_num_threads()/=3)error stop 'needs 3 OpenMP workers'
    select case(omp_get_thread_num())
    case(0)
       valid(1)=exact(x(:,:nc))
       if(valid(1))call method(x,weights,y)
    case(1)
       valid(2)=exact(x(:,nc+1:last))
       if(valid(2))call metal_rows(x(:,nc+1:last),y(:,nc+1:last))
    case(2)
       valid(3)=exact(x(:,last+1:))
       if(valid(3))call ane_rows(x(:,last+1:),y(:,last+1:))
    end select
    !$omp end parallel
    split=all(valid)
    if(.not.split)call fpp_full(x,weights,y)
  end subroutine
  subroutine serial(x,y)
    real(c_float),intent(in)::x(k,m)
    real(c_float),intent(out)::y(n,m)
    if(.not.exact(x))error stop 'serial needs exact inputs'
    call fpp_cpu(x,weights,y)
    call metal_rows(x(:,nc+1:nc+ng),y(:,nc+1:nc+ng))
    call ane_rows(x(:,nc+ng+1:),y(:,nc+ng+1:))
  end subroutine
end module
