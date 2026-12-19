! Independent native caller, one invocation per trial. All kernels use a C ABI.
program compare
  use iso_c_binding
  use iso_fortran_env,only:int32,int64,error_unit
  implicit none
  integer,parameter::dp=c_double,sp=c_float,rounds=7,nmax=512*129
  interface
    subroutine kernel(a,b,y)bind(c)
      import c_ptr
      type(c_ptr),value::a,b,y
    end subroutine
  end interface
  procedure(kernel),bind(c)::gnu_map,llvm_map,c_map,g_map,gnu_dot,llvm_dot,c_dot,g_dot
  procedure(kernel),bind(c)::gnu_map64,llvm_map64,c_map64,g_map64
  procedure(kernel),bind(c)::gnu_gemm32,llvm_gemm32,c_gemm32,g_gemm32,c_row32,g_row32,c_alt32,g_alt32,apple_gemm32
  procedure(kernel),bind(c)::gnu_gemm64,llvm_gemm64,c_gemm64,g_gemm64,c_row64,g_row64,c_alt64,g_alt64,apple_gemm64
  procedure(kernel),bind(c)::gnu_gemm_tail,llvm_gemm_tail,c_gemm_tail,g_gemm_tail,apple_gemm_tail
  procedure(kernel),bind(c)::gnu_batch,llvm_batch,c_batch,g_batch,apple_batch
  procedure(kernel),bind(c)::gnu_bias,llvm_bias,c_bias,g_bias,gnu_permute,llvm_permute,c_permute,g_permute
#ifdef FPP_RUST
  procedure(kernel),bind(c)::r_map,r_dot,r_map64,r_bias,r_permute,r_gemm_tail,r_batch
  procedure(kernel),bind(c)::r_row32,r_gemm32,r_alt32,r_row64,r_gemm64,r_alt64
#endif
  type impl
    character(16) :: name
    procedure(kernel),pointer,nopass::run
  end type
  real(sp),target :: x(nmax),y(nmax),out(nmax),ref(nmax)
  real(dp),target :: a(nmax),b(nmax),z(nmax),want(nmax)
  integer i,j,k,m,t,run
  integer(int64) seed
  character(20) raw
  call get_command_argument(1,raw);read(raw,*)run
  if(run<1)error stop 'trial number'
  do t=0,1
    seed=42109+7919*run
    do i=1,nmax
      a(i)=nextval();b(i)=nextval()
    end do
    x=real(a,sp);y=real(b,sp)
    ref=max(0._sp,1.25_sp*x-.75_sp*y+.125_sp)
    call measure('map',65539,320,[impl('F++GNU',gnu_map), &
#ifdef FPP_RUST
        impl('Rust',r_map), &
#endif
        impl('F++LLVM',llvm_map),impl('Clang',c_map),impl('GCC',g_map)],4)
    ref(1)=0
    do i=1,65539
      ref(1)=ref(1)+x(i)*y(i)
    end do
    call measure('dot',1,88,[impl('F++GNU',gnu_dot), &
#ifdef FPP_RUST
        impl('Rust',r_dot), &
#endif
        impl('F++LLVM',llvm_dot),impl('Clang',c_dot),impl('GCC',g_dot)],4)
    want=(a+b)*(a-b)
    call measure('map64',32771,480,[impl('F++GNU',gnu_map64), &
#ifdef FPP_RUST
        impl('Rust',r_map64), &
#endif
        impl('F++LLVM',llvm_map64), &
        impl('Clang',c_map64),impl('GCC',g_map64)],8)
    call reference(128,128,128)
    call measure('gemm32',128*128,42,[impl('F++GNU',gnu_gemm32), &
#ifdef FPP_RUST
        impl('Rust-tile',r_gemm32),impl('Rust-alt',r_alt32),impl('Rust-row',r_row32), &
#endif
        impl('F++LLVM',llvm_gemm32), &
        impl('Clang-tile',c_gemm32),impl('GCC-tile',g_gemm32),impl('Clang-row',c_row32),impl('GCC-row',g_row32), &
        impl('Clang-alt',c_alt32),impl('GCC-alt',g_alt32),impl('Accelerate',apple_gemm32)],4)
    want=0
    do i=0,95
      do j=1,96
        do k=0,95
          want(i*96+j)=want(i*96+j)+a(i*96+k+1)*b(k*96+j)
        end do
      end do
    end do
    call measure('gemm64',96*96,44,[impl('F++GNU',gnu_gemm64), &
#ifdef FPP_RUST
        impl('Rust-tile',r_gemm64),impl('Rust-alt',r_alt64),impl('Rust-row',r_row64), &
#endif
        impl('F++LLVM',llvm_gemm64), &
        impl('Clang-tile',c_gemm64),impl('GCC-tile',g_gemm64),impl('Clang-row',c_row64),impl('GCC-row',g_row64), &
        impl('Clang-alt',c_alt64),impl('GCC-alt',g_alt64),impl('Accelerate',apple_gemm64)],8)
    call reference(31,47,35)
    call measure('gemm_tail',31*35,800,[impl('F++GNU',gnu_gemm_tail), &
#ifdef FPP_RUST
        impl('Rust',r_gemm_tail), &
#endif
        impl('F++LLVM',llvm_gemm_tail), &
        impl('Clang',c_gemm_tail),impl('GCC',g_gemm_tail),impl('Accelerate',apple_gemm_tail)],4)
    call reference(504,48,35)
    call measure('batch',504*35,56,[impl('F++GNU',gnu_batch), &
#ifdef FPP_RUST
        impl('Rust',r_batch), &
#endif
        impl('F++LLVM',llvm_batch), &
        impl('Clang',c_batch),impl('GCC',g_batch),impl('Accelerate',apple_batch)],4)
    do i=0,511
      do j=1,129
        ref(i*129+j)=max(0._sp,x(i*129+j)+y(j))
      end do
    end do
    call measure('bias',nmax,224,[impl('F++GNU',gnu_bias), &
#ifdef FPP_RUST
        impl('Rust',r_bias), &
#endif
        impl('F++LLVM',llvm_bias),impl('Clang',c_bias),impl('GCC',g_bias)],4)
    do k=0,7
      do i=0,31
        do j=0,34
          m=k*32*35+j*32+i+1
          ref(m)=x(k*32*35+i*35+j+1)+y(m)
        end do
      end do
    end do
    call measure('permute',8*32*35,530,[impl('F++GNU',gnu_permute), &
#ifdef FPP_RUST
        impl('Rust',r_permute), &
#endif
        impl('F++LLVM',llvm_permute), &
        impl('Clang',c_permute),impl('GCC',g_permute)],4)
  end do
contains
  function nextval()result(v)
    real(dp)v
    seed=mod(48271_int64*seed,2147483647_int64)
    if(t==0)then
      v=real(mod(seed,31_int64)-15,dp)/16
    else
      v=real(mod(seed,20001_int64)-10000,dp)/9991
    end if
  end function
  subroutine reference(rows,depth,cols)
    integer,intent(in)::rows,depth,cols
    integer h,l,w
    ref=0
    do h=0,rows-1
      do l=1,cols
        do w=0,depth-1
          ref(h*cols+l)=ref(h*cols+l)+x(h*depth+w+1)*y(w*cols+l)
        end do
      end do
    end do
  end subroutine
  subroutine measure(id,len,reps,cases,bytes)
    use ieee_arithmetic,only:ieee_is_finite
    character(*),intent(in)::id
    integer,intent(in)::len,reps,bytes
    type(impl),intent(in)::cases(:)
    type(c_ptr)::left,right,output
    integer r,step,p,h,repeat_count,mismatch
    integer(int64)begin,finish,hz
    real(dp)us,err
    if(bytes==4)then
      left=c_loc(x);right=c_loc(y);output=c_loc(out)
    else
      left=c_loc(a);right=c_loc(b);output=c_loc(z)
    end if
    call system_clock(count_rate=hz)
    do r=0,merge(rounds,0,t==0)
      repeat_count=merge(1,reps,r==0)
      do step=1,size(cases)
        p=modulo(step+run+r-2,size(cases))+1
        if(bytes==4)then
          out=-999
        else
          z=-999
        end if
        call system_clock(begin)
        do h=1,repeat_count
          call cases(p)%run(left,right,output)
        end do
        call system_clock(finish)
        us=(finish-begin)*1.0e6_dp/hz/repeat_count
        if(bytes==4)then
          mismatch=count(transfer(out(:len),0_int32,len)/=transfer(ref(:len),0_int32,len))
          err=real(maxval(abs(out(:len)-ref(:len))),dp)
        else
          mismatch=count(transfer(z(:len),0_int64,len)/=transfer(want(:len),0_int64,len))
          err=maxval(abs(z(:len)-want(:len)))
        end if
        print '(i0,",",a,",",a,",",4(i0,","),f0.7,",",i0,",",es16.8e3)', &
          run,id,trim(cases(p)%name),t,r,repeat_count,len,us,mismatch,err
        if(.not.ieee_is_finite(err))error stop 'nonfinite error'
        if(mismatch/=0.and.(t==0.or.cases(p)%name/='Accelerate'))then
          write(error_unit,*)id,trim(cases(p)%name),mismatch,err
          error stop 'bit mismatch'
        end if
      end do
    end do
  end subroutine
end program
