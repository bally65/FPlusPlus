! Link this driver once per layout. Reuse the very same executable and
! matrix input for both packages to isolate the changed Core ML generator.
program projection
#ifdef FIXED
  use hybrid
#else
  use adaptive
#endif
  implicit none
  character(4096) dir,path
  integer(int64) tick,beginning,loaded,start,done
  integer j
  type(c_ptr) pool
  real(c_float),allocatable :: reference(:,:)
#ifdef FIXED
  real(c_float),allocatable :: x(:,:),y(:,:)
  logical split
#else
  type(layout) p
#endif
  if(command_argument_count()/=2)error stop "expected a bundle and FP32 input"
  call get_command_argument(1,dir)
  call get_command_argument(2,path)
  call system_clock(count_rate=tick)
  call system_clock(beginning)
  pool=pushpool()
#ifdef FIXED
  allocate(x(k,m),y(n,m))
  call init(trim(dir))
#else
  call initialize(trim(dir))
  p=layout(nc,m-nc-na,na,1)
#endif
  call system_clock(loaded)
  allocate(reference(n,m))
#ifdef FIXED
  call readraw(trim(path),x)
  call fpp_full(x,weights,reference)
#else
  call read_matrix(trim(path),x)
  call fpp_all(x,w,reference)
#endif
  ! The first three calls include first-use effects. Report them separately.
  do j=-2,21
    call system_clock(start)
#ifdef FIXED
    call predict(x,y,fpp_cpu,split)
    if(.not.split)error stop "expected the three-part path"
#else
    call execute_plan(p,fpp_part)
#endif
    call system_clock(done)
    if(any(transfer(y,0_int32,n*m)/=transfer(reference,0_int32,n*m)))error stop "FP32 mismatch"
    write(*,'(i0,2(",",f0.3),",",i0)') j,(loaded-beginning)*1.0d6/tick,(done-start)*1.0d6/tick,n*m
  end do
  call poppool(pool)
end program
