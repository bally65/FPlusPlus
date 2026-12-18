program dense_bench
  use hybrid
  implicit none
  procedure(callback),bind(c)::cpp_part,cpp_full,cpp_blas
  type(c_ptr)::pool
  character(4096)::dir,path
  character(16),parameter::labels(*)=[character(16)::'tri','serial','metal','cpp_slab_tri','cpp_blas','cpp_cpu','fpp_cpu']
  real(c_float),allocatable::x(:,:),y(:,:),ref(:,:)
  integer::i,j,q,r,rounds
  integer,parameter::order(7)=[0,1,6,2,5,3,4]
  integer(int64)::hz,t0,t1
  logical::used
  if(any([m,k,n,nc]/=[1024,1024,1024,16]))error stop 'dense1024 only'
  allocate(x(k,m),y(n,m),ref(n,m))
  call get_command_argument(1,dir);call get_command_argument(2,path)
  call readraw(trim(path),x)
  rounds=42
  call get_command_argument(3,path)
  if(len_trim(path)>0)read(path,*)rounds
  call system_clock(count_rate=hz)
  pool=pushpool()
  call system_clock(t0)
  call init(trim(dir))
  call system_clock(t1)
  write(error_unit,*)'initialization_ms',1.d3*(t1-t0)/hz
  if(.not.exact(x))error stop 'incorrect test data'
  ! Negative case: arbitrary data must bypass low precision and use the full kernel.
  y=x
  x(1,1)=0.0625
  call fpp_full(x,weights,ref)
  call predict(x,y,fpp_cpu,used)
  if(used.or.any(transfer(y,0_int32,n*m)/=transfer(ref,0_int32,n*m)))error stop 'fallback mismatch'
  call get_command_argument(2,path);call readraw(trim(path),x)
  write(error_unit,*)'non-ternary fallback PASS'
  print '(a)','round,method,us,outputs'
  do r=-1,rounds
    ! Change signs before each round, leave the reference outside timing.
    q=1+modulo(r,m)
    x(:,q)=-x(:,q)
    call cpp_blas(x,weights,ref)
    do j=1,size(labels)
      i=modulo(order(merge(j,8-j,modulo(r-1,14)<7))+r-1,7)+1
      y=-9999
      call system_clock(t0)
      select case(i)
      case(1)
        call predict(x,y,fpp_cpu,used)
      case(2)
        call serial(x,y)
      case(3)
        call metal_rows(x,y)
      case(4)
        call predict(x,y,cpp_part,used)
      case(5)
        call cpp_blas(x,weights,y)
      case(6)
        call cpp_full(x,weights,y)
      case(7)
        call fpp_full(x,weights,y)
      end select
      call system_clock(t1)
      if((i==1.or.i==4).and..not.used)error stop 'unexpected CPU fallback'
      if(any(transfer(y,0_int32,n*m)/=transfer(ref,0_int32,n*m)))then
        write(error_unit,*)trim(labels(i)),r,count(y/=ref)
        error stop 'bitwise mismatch'
      end if
      if(r>0)print '(i0,",",a,",",f0.6,",",i0)',r,trim(labels(i)),1.d6*(t1-t0)/hz,n*m
    end do
  end do
  call poppool(pool)
  write(error_unit,*)'PASS all',rounds,'rounds plus two warmups'
end program
