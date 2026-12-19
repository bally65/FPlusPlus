! GPU-only OpenCL 1.2 host. Every hidden activation and score is copied back.
program validate_opencl
  use fpp_cl_api
  use iso_fortran_env,only:error_unit
  use reuse_work,only:n,batch,x,w1,w2,w3,b1,b2,b3,h1,h2,scores,r1,r2,r3,prepare,differences
  implicit none
  integer,parameter :: layers=3,counts(4)=[784,512,256,10],batches=n/batch
  type(c_ptr),parameter :: nil=c_null_ptr
  type(c_ptr),target :: platforms(32),device,buffer(10),events(layers,batches)
  type(c_ptr) context,queue,programs(layers),kernels(layers)
  integer(c_int),target :: rc,number
  integer(c_int) blocking
  logical pending
  integer(c_size_t),target :: group,work,requested,limit,device_group,kernel_group(3)
  integer(c_size_t),allocatable,target :: max_items(:)
  integer(c_int),target :: ndim
  integer(c_int64_t),target :: begin_ns(layers,batches),end_ns(layers,batches)
  integer(c_int64_t) start,ready,finish,rate,launched
  integer(c_size_t) bytes(10)
  character(4096) folder
  character(16) arg
  character(n) labels
  integer i,j,k,io,errors(3)
  if(command_argument_count()/=3)error stop "expected kernel folder, group size and blocking or queued"
  call get_command_argument(3,arg,status=io)
  if(io/=0.or.(arg/='blocking'.and.arg/='queued'))error stop "invalid submission mode"
  blocking=merge(1_c_int,0_c_int,arg=='blocking')
  pending=.false.
  call get_command_argument(1,folder,status=io)
  if(io/=0.or.len_trim(folder)==0)error stop "bad source folder"
  call get_command_argument(2,arg,status=io)
  if(io/=0.or.verify(trim(arg),'0123456789')/=0)error stop "invalid local size"
  read(arg,*,iostat=io)group
  if(io/=0.or.group<1.or.group>1024)error stop "unsupported local size"
  if(c_sizeof(nil)/=8.or.c_sizeof(group)/=8)error stop "64-bit OpenCL host required"
  call prepare()
  scores=-133.25;h1=-133.25;h2=-133.25
  number=0;device=nil;context=nil;queue=nil;buffer=nil;programs=nil;kernels=nil;events=nil
  call system_clock(start,rate)
  rc=cl_Platforms(size(platforms),c_loc(platforms),c_loc(number))
  if(rc/=0.or.number<1)goto 900
  do i=1,min(number,size(platforms))
    rc=cl_Devices(platforms(i),4_c_int64_t,1,c_loc(device),nil)
    if(rc==0.and.c_associated(device))exit
    if(rc/=-1)goto 900
  end do
  if(rc/=0.or..not.c_associated(device))goto 900
  call info('GPU',int(z'102b'))
  call info('VENDOR',int(z'102c'))
  call info('DRIVER',int(z'102d'))
  call info('OPENCL',int(z'102f'))
  if(rc/=0)goto 900
  requested=group;ndim=0
  rc=cl_DeviceInfo(device,int(z'1003'),c_sizeof(ndim),c_loc(ndim),nil)
  if(rc/=0)goto 900
  if(ndim<1.or.ndim>4096)then
    rc=-2013;goto 900
  end if
  allocate(max_items(ndim))
  rc=cl_DeviceInfo(device,int(z'1005'),c_sizeof(max_items),c_loc(max_items),nil)
  if(rc/=0)goto 900
  rc=cl_DeviceInfo(device,int(z'1004'),c_sizeof(device_group),c_loc(device_group),nil)
  if(rc/=0)goto 900
  context=cl_Context(nil,1,c_loc(device),c_null_funptr,nil,c_loc(rc))
  if(rc/=0)goto 900
  queue=cl_Queue(context,device,2_c_int64_t,c_loc(rc))
  if(rc/=0)goto 900
  do i=1,layers
    call compile_layer(i,trim(folder)//'/layer'//achar(48+i)//'.cl')
    if(rc/=0)goto 900
    rc=cl_KernelInfo(kernels(i),device,int(z'11B0'),c_sizeof(group),c_loc(kernel_group(i)),nil)
    if(rc/=0)goto 900
  end do
  limit=min(device_group,max_items(1),minval(kernel_group))
  if(limit<1)then
    rc=-2014;goto 900
  end if
  group=min(requested,limit)
  print '(a,6(1x,i0))',"LIMITS",requested,max_items(1),device_group,kernel_group
  bytes(1:4)=int(counts,c_size_t)*batch*4
  bytes(5:)=4_c_size_t*[size(w1),size(w2),size(w3),size(b1),size(b2),size(b3)]
  do i=1,10
    buffer(i)=cl_Storage(context,merge(4_c_int64_t,1_c_int64_t,i>4.or.i==1),bytes(i),nil,c_loc(rc))
    if(rc/=0)goto 900
  end do
  do i=1,layers
    do j=1,4
      select case(j)
      case(1);k=i
      case(2);k=4+i
      case(3);k=7+i
      case(4);k=i+1
      end select
      rc=cl_KernelArg(kernels(i),j-1,c_sizeof(nil),c_loc(buffer(k)))
      if(rc/=0)goto 900
    end do
  end do
  ! All host buffers are module-owned TARGETs. The queue is in order.
  ! An input or destination remains live through the final synchronization.
  call system_clock(ready)
  pending=.true.
  call upload(5,c_loc(w1),size(w1));call upload(6,c_loc(w2),size(w2));call upload(7,c_loc(w3),size(w3))
  call upload(8,c_loc(b1),size(b1));call upload(9,c_loc(b2),size(b2));call upload(10,c_loc(b3),size(b3))
  if(rc/=0)goto 900
  call system_clock(launched)
  do j=1,batches
    k=(j-1)*batch+1
    call upload(1,c_loc(x(1,k)),size(x,1)*batch)
    if(rc/=0)goto 900
    do i=1,layers
      work=((batch*counts(i+1)+group-1)/group)*group
      rc=cl_Launch(queue,kernels(i),1,nil,c_loc(work),c_loc(group),0,nil,c_loc(events(i,j)))
      if(rc/=0)goto 900
    end do
    call download(2,c_loc(h1(1,k)),size(h1,1)*batch)
    call download(3,c_loc(h2(1,k)),size(h2,1)*batch)
    call download(4,c_loc(scores(1,k)),size(scores,1)*batch)
    if(rc/=0)goto 900
  end do
  rc=cl_Finish(queue)
  if(rc/=0)goto 900
  pending=.false.
  do j=1,batches
    do i=1,layers
      rc=cl_Profile(events(i,j),int(z'1282'),8_c_size_t,c_loc(begin_ns(i,j)),nil)
      if(rc/=0)goto 900
      rc=cl_Profile(events(i,j),int(z'1283'),8_c_size_t,c_loc(end_ns(i,j)),nil)
      if(rc/=0)goto 900
      if(end_ns(i,j)<=begin_ns(i,j))then
        rc=-2001;goto 900
      end if
    end do
  end do
900 continue
  if(pending.and.c_associated(queue))call preserve(cl_Finish(queue))
  if(.not.c_associated(device).and.rc==0)rc=-2002
  do j=batches,1,-1
    do i=layers,1,-1
      if(c_associated(events(i,j)))call preserve(cl_ReleaseEvent(events(i,j)))
    end do
  end do
  do i=10,1,-1
    if(c_associated(buffer(i)))call preserve(cl_ReleaseMem(buffer(i)))
  end do
  do i=layers,1,-1
    if(c_associated(kernels(i)))call preserve(cl_ReleaseKernel(kernels(i)))
    if(c_associated(programs(i)))call preserve(cl_ReleaseProgram(programs(i)))
  end do
  if(c_associated(queue))call preserve(cl_ReleaseQueue(queue))
  if(c_associated(context))call preserve(cl_ReleaseContext(context))
  call system_clock(finish)
  if(rc/=0)then
    write(error_unit,'(a,i0)')"OpenCL status ",rc
    flush(error_unit)
    stop 1,quiet=.true.
  end if
  errors=[differences(r1,h1),differences(r2,h2),differences(r3,scores)]
  print '(a,3(1x,i0))',"DIFF",errors
  if(any(errors/=0))error stop "different FP32 bits"
  if(start>=ready.or.ready>launched.or.launched>=finish.or.rate<=0)error stop "bad clock"
  print '(a,6(1x,i0))',"HOST",group,rate,ready-start,launched-ready,finish-start,blocking
  do j=1,batches
    do i=1,layers
      print '(a,4(1x,i0))',"EVENT",j,i,begin_ns(i,j)-begin_ns(1,1),end_ns(i,j)-begin_ns(1,1)
    end do
  end do
  do i=1,n
    labels(i:i)=achar(47+maxloc(scores(:,i),dim=1))
  end do
  print '(a)',"CLASSES "//labels
contains
  subroutine preserve(status)
    integer(c_int),intent(in) :: status
    if(rc==0)rc=status
  end subroutine

  subroutine info(key,field)
    character(*),intent(in) :: key
    integer,intent(in) :: field
    character(1024),target :: raw
    if(rc/=0)return
    raw=c_null_char
    rc=cl_DeviceInfo(device,field,len(raw,kind=c_size_t),c_loc(raw),nil)
    if(rc==0)print '(a,1x,a)',key,trim(raw(:index(raw,c_null_char)-1))
  end subroutine

  subroutine compile_layer(id,path)
    integer,intent(in) :: id
    character(*),intent(in) :: path
    type(c_ptr),target :: text
    integer f,stat,sz
    character(:),allocatable,target :: code
    character(16384),target :: log
    character(14),target :: options='-cl-std=CL1.2'//c_null_char
    character(6),target :: entry='fplus'//c_null_char
    rc=-2010
    open(newunit=f,file=path,status='old',access='stream',action='read',form='unformatted',iostat=stat)
    if(stat/=0)return
    inquire(unit=f,size=sz)
    if(sz<1.or.sz>1048576)then
      close(f);return
    end if
    allocate(character(sz+1)::code)
    read(f,iostat=stat)code(:sz)
    close(f)
    if(stat/=0.or.index(code(:sz),c_null_char)/=0)return
    code(sz+1:)=c_null_char;text=c_loc(code(1:1))
    programs(id)=cl_ProgramSource(context,1,c_loc(text),nil,c_loc(rc))
    if(rc/=0)return
    rc=cl_Compile(programs(id),1,c_loc(device),c_loc(options),c_null_funptr,nil)
    if(rc/=0)then
      log=c_null_char
      stat=cl_CompileInfo(programs(id),device,int(z'1183'),len(log,kind=c_size_t),c_loc(log),nil)
      if(stat==0)write(error_unit,'(a)')log(:index(log,c_null_char)-1)
      return
    end if
    kernels(id)=cl_Kernel(programs(id),c_loc(entry),c_loc(rc))
  end subroutine

  subroutine upload(id,address,count)
    integer,intent(in) :: id,count
    type(c_ptr),value :: address
    if(rc/=0)return
    if(int(count,c_size_t)*4/=bytes(id))then
      rc=-2011;return
    end if
    rc=cl_Write(queue,buffer(id),blocking,0_c_size_t,bytes(id),address,0,nil,nil)
  end subroutine

  subroutine download(id,address,count)
    integer,intent(in) :: id,count
    type(c_ptr),value :: address
    if(rc/=0)return
    if(int(count,c_size_t)*4/=bytes(id))then
      rc=-2012;return
    end if
    rc=cl_Read(queue,buffer(id),blocking,0_c_size_t,bytes(id),address,0,nil,nil)
  end subroutine
end program
