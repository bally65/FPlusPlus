! A single Fortran caller times separately compiled C ABI kernels. No LTO.
program compare
  use iso_c_binding
  use iso_fortran_env,only:int64,int32,error_unit
  implicit none
  integer,parameter::rounds=72
  interface
    subroutine kernel(a,b,y)bind(c)
      import c_ptr
      type(c_ptr),value::a,b,y
    end subroutine
  end interface
  procedure(kernel),bind(c)::f_map,ir_map,c_map,g_map,f_dot,c_dot,g_dot
  procedure(kernel),bind(c)::f_gemm32,c_gemm32,g_gemm32,c_row32,g_row32,c_alt32,g_alt32
  procedure(kernel),bind(c)::f_gemm64,c_gemm64,g_gemm64,c_row64,g_row64,c_alt64,g_alt64
  type impl
    character(16) :: name
    procedure(kernel),pointer,nopass::run
  end type
  real(c_float),allocatable,target::x(:),y(:),out(:),ref(:)
  real(c_double),allocatable,target::a(:),b(:),z(:),want(:)
  integer::i,j,k,n
  integer(int64)::seed
  seed=42109
  print '(a)','case,implementation,round,repeats,us'
  n=65539
  allocate(x(n),y(n),out(n),ref(n))
  do i=1,n
    x(i)=real(nextval(),c_float)/9991;y(i)=real(nextval(),c_float)/9991
  end do
  ref=max(0.0,1.25*x-.75*y+.125)
  call measure('map',n,600,[impl('F++',f_map),impl('F++IR',ir_map),impl('Clang++',c_map),impl('G++',g_map)],4)
  ref(1)=0
  do i=1,n
    ref(1)=ref(1)+x(i)*y(i)
  end do
  call measure('dot',1,100,[impl('F++',f_dot),impl('Clang++',c_dot),impl('G++',g_dot)],4)
  n=128
  ref=0
  do i=0,n-1
    do j=1,n
      do k=0,n-1
        ref(i*n+j)=ref(i*n+j)+x(i*n+k+1)*y(k*n+j)
      end do
    end do
  end do
  call measure('gemm32',n*n,20,[impl('F++',f_gemm32),impl('Clang++tile',c_gemm32),impl('G++tile',g_gemm32), &
      impl('Clang++row',c_row32),impl('G++row',g_row32),impl('Clang++alt',c_alt32),impl('G++alt',g_alt32)],4)
  n=96
  allocate(a(n*n),b(n*n),z(n*n),want(n*n))
  do i=1,n*n
    a(i)=real(nextval(),c_double)/9991;b(i)=real(nextval(),c_double)/9991
  end do
  want=0
  do i=0,n-1
    do j=1,n
      do k=0,n-1
        want(i*n+j)=want(i*n+j)+a(i*n+k+1)*b(k*n+j)
      end do
    end do
  end do
  call measure('gemm64',n*n,20,[impl('F++',f_gemm64),impl('Clang++tile',c_gemm64),impl('G++tile',g_gemm64), &
      impl('Clang++row',c_row64),impl('G++row',g_row64),impl('Clang++alt',c_alt64),impl('G++alt',g_alt64)],8)
contains
  function nextval() result(xv)
    integer::xv
    seed=mod(48271_int64*seed,2147483647_int64)
    xv=int(mod(seed,20001_int64))-10000
  end function
  subroutine measure(task,len,reps,cases,bytes)
    character(*),intent(in)::task
    integer,intent(in)::len,reps,bytes
    type(impl),intent(in)::cases(:)
    type(c_ptr)::left,right,output
    integer::r,t,p,m,h,s
    integer(int64)::begin,finish,hz
    real(c_double)::us,times(rounds,size(cases)),ordered(rounds),key
    if(bytes==4)then
      left=c_loc(x);right=c_loc(y);output=c_loc(out)
    else
      left=c_loc(a);right=c_loc(b);output=c_loc(z)
    end if
    call system_clock(count_rate=hz)
    m=size(cases)
    do r=-1,rounds
      do t=1,m
        p=modulo(r+t-2,m)+1
        if(bytes==4)then
          out=-989
        else
          z=-989
        end if
        call system_clock(begin)
        do h=1,reps
          call cases(p)%run(left,right,output)
        end do
        call system_clock(finish)
        us=(finish-begin)*1.e6_c_double/hz/reps
        if(bytes==4)then
          if(any(transfer(out(:len),0_int32,len)/=transfer(ref(:len),0_int32,len)))error stop 'FP32 mismatch'
        else
          if(any(transfer(z,0_int64,len)/=transfer(want,0_int64,len)))error stop 'FP64 mismatch'
        end if
        if(r>0)then
          times(r,p)=us
          print '(a,",",a,",",i0,",",i0,",",f0.6)',task,trim(cases(p)%name),r,reps,us
        end if
      end do
    end do
    do p=1,m
      ordered=times(:,p)
      do s=2,rounds
        key=ordered(s);h=s-1
        do while(h>0)
          if(ordered(h)<=key)exit
          ordered(h+1)=ordered(h);h=h-1
        end do
        ordered(h+1)=key
      end do
      write(error_unit,'(a,1x,a,1x,f10.5,a,i0,a)')task,cases(p)%name, &
           (ordered(rounds/2)+ordered(rounds/2+1))/2,' us, ',len,' bitwise PASS'
    end do
  end subroutine
end program
