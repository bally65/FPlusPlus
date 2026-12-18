program fxauto
  use adaptive
  implicit none
  character(4096)::dir,file,dest,arg
  real(c_float),allocatable::ref(:,:),input(:,:)
  integer::u,j,reps
  type(c_ptr)::pool
  type(layout)::p
  logical forced
  logical batch
  integer(int64) bytes,records,record
  integer in_unit
  integer cls
  type(layout) profiles(0:3)
  logical stored(0:3)
  if(command_argument_count()<2.or.command_argument_count()>4)error stop 'fxauto IN OUT [batch|verify-repeats] [triple]'
  call get_command_argument(0,dir);dir=dir(:index(dir,'/',back=.true.))
  if(len_trim(dir)==0)dir='./'
  call get_command_argument(1,file);call get_command_argument(2,dest)
  if(trim(file)==trim(dest))error stop 'use a different output file'
  reps=1;batch=.false.
  if(command_argument_count()>=3)then
    call get_command_argument(3,arg)
    batch=(arg=='batch')
    if(.not.batch)read(arg,*)reps
    if(reps<1)error stop 'invalid repetitions'
  end if
  forced=command_argument_count()==4
  if(forced)then
    call get_command_argument(4,arg)
    if(arg/='triple')error stop 'expected triple'
  end if
  call get_environment_variable('FPP_ATTACH',arg)
  if(arg=='1')call sleep(8)
  pool=pushpool()
  call initialize(trim(dir))
  if(batch)then
    if(forced)error stop 'batch chooses its own partitions'
    open(newunit=in_unit,file=trim(file),status='old',access='stream',form='unformatted',action='read')
    inquire(unit=in_unit,size=bytes)
    if(bytes==0.or.mod(bytes,4_int64*k*m)/=0)error stop 'invalid batch size'
    records=bytes/(4_int64*k*m)
    open(newunit=u,file=trim(dest),status='new',access='stream',form='unformatted')
    stored=.false.
    do record=1,records
      read(in_unit)x
      cls=domain(x)
      if(.not.stored(cls))then
        allocate(input(k,m));input=x
        write(arg,'(i0)')cls
        call tune(trim(dest)//'.class'//trim(arg)//'.csv',cls==3,cls)
        x=input;deallocate(input)
        profiles(cls)=best;stored(cls)=.true.
      end if
      call execute_plan(profiles(cls),fpp_part)
      write(u)y
    end do
    close(in_unit);close(u)
    print *, 'batch records',records,'plans',count(stored)
    call poppool(pool)
    stop
  else if(forced)then
    p=layout(nc,m-nc-na,na,1)
    call read_matrix(trim(file),x)
  else
    allocate(input(k,m));call read_matrix(trim(file),input)
    cls=domain(input)
    call tune(trim(dest)//'.tune.csv',cls==3,cls)
    x=input
    deallocate(input)
    p=best
  end if
  if(command_argument_count()>=3)then
    allocate(ref(n,m));call fpp_all(x,w,ref)
  end if
  do j=1,reps
    call execute_plan(p,fpp_part)
    if(allocated(ref))then
      if(.not.same(ref,y))error stop 'output mismatch'
    end if
  end do
  open(newunit=u,file=trim(dest),status='replace',access='stream',form='unformatted')
  write(u)y
  close(u)
  print *, 'scheduled CPU GPU CoreML',p%cpu,p%gpu,p%ane
  print *, 'ANE preferred',ane_preferred
  print *, 'corrected words',repaired,'certified words',certified
  if(allocated(ref))print *, 'bitwise PASS',reps,n*m
  call poppool(pool)
end program
