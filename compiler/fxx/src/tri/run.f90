program fxtri
  use hybrid
  implicit none
  character(4096)::dir,file,dest,arg
  real(c_float),allocatable::x(:,:),y(:,:),ref(:,:)
  integer::u,j,reps
  type(c_ptr)::pool
  logical::split
  allocate(x(k,m),y(n,m))
  if(command_argument_count()<2)error stop 'fxtri INPUT.f32 OUTPUT.f32 [verify-repeats]'
  call get_command_argument(0,dir);dir=dir(:index(dir,'/',back=.true.))
  if(len_trim(dir)==0)dir='./'
  call get_command_argument(1,file);call get_command_argument(2,dest)
  reps=1
  if(command_argument_count()==3)then
    call get_command_argument(3,arg)
    read(arg,*)reps
    if(reps<1)error stop 'invalid repetitions'
  end if
  pool=pushpool()
  call readraw(trim(file),x)
  call init(trim(dir))
  if(command_argument_count()==3)then
    allocate(ref(n,m));call fpp_full(x,weights,ref)
  end if
  do j=1,reps
    call predict(x,y,fpp_cpu,split)
    if(allocated(ref))then
      if(any(transfer(y,0_int32,n*m)/=transfer(ref,0_int32,n*m)))error stop 'output mismatch'
    end if
  end do
  open(newunit=u,file=trim(dest),status='replace',access='stream',form='unformatted')
  write(u)y
  close(u)
  if(split)then
    print *, 'requested rows CPU/Metal/CoreML',nc,ng,na
  else
    print *, 'CPU fallback: non-ternary input'
  end if
  if(allocated(ref))print *, 'bitwise PASS',reps,n*m
  call poppool(pool)
end program
