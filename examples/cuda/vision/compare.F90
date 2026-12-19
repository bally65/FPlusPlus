! End-to-end validation for the fixed three-layer F++ CUDA example.
! Build with FPP_CPU_TRACE only for the local thread-IR conformance fixture.
program compare_mnist
  use iso_c_binding
  use fpp_cuda,only:infer_mnist
#ifdef FPP_CPU_TRACE
  use cpu_driver_fixture,only:expect_status,inspect_calls
#endif
  implicit none
  integer,parameter::batch=100,hidden=512,second=256,outputs=10,features=784
  integer,parameter::sizes(10)=[32,48,64,96,128,160,192,224,256,512]
  real(c_float),allocatable::w1(:,:),w2(:,:),w3(:,:),b1(:),b2(:),b3(:)
  real(c_float),allocatable::input(:,:),a(:,:),b(:,:),result(:,:),h1(:,:),h2(:,:),scores(:,:)
  integer(c_int8_t),allocatable::pixels(:,:),labels(:)
  integer(c_int) rc
  integer n,g,t,first,last,i,k,correct,errors,classification,total,observations,unit,width,shift
  integer(8) bytes
#ifdef FPP_CUDA_PROFILE
  integer(c_int64_t) clock_start,clock_finish,rate
#endif
  character(4096) files(3),folder,model,dataset
  character(:),allocatable::classes
  logical real_inputs
  character(8) rotation
  call get_environment_variable("FPP_CUDA_ROTATION",rotation,status=rc)
  shift=0
  if(rc==-1)error stop "invalid block rotation"
  if(rc==0.and.len_trim(rotation)>0)then
    if(verify(trim(rotation),"0123456789")/=0)error stop "invalid block rotation"
    read(rotation,*,iostat=rc)shift
    if(rc/=0.or.shift<0.or.shift>=10)error stop "invalid block rotation"
  end if
  if(command_argument_count()/=1.and.command_argument_count()/=3)error stop "PTX_DIR [MODEL_DIR DATA_DIR]"
  real_inputs=command_argument_count()==3
  call get_command_argument(1,folder,status=rc)
  if(rc/=0.or.len_trim(folder)<1.or.len_trim(folder)>4000)error stop 'invalid PTX directory'
  do i=1,3
    files(i)=trim(folder)//"/layer"//achar(48+i)//".ptx"
    open(newunit=unit,file=trim(files(i)),status='old',action='read')
    inquire(unit=unit,size=bytes)
    if(bytes<=0)error stop "empty PTX file"
    close(unit)
  end do
  allocate(w1(hidden,features),w2(second,hidden),w3(outputs,second),b1(hidden),b2(second),b3(outputs))
  n=merge(10000,1000,real_inputs)
  allocate(input(features,n),labels(n))
  if(real_inputs)then
    call get_command_argument(2,model,status=rc)
    if(rc/=0)error stop 'invalid model directory'
    call get_command_argument(3,dataset,status=rc)
    if(rc/=0)error stop 'invalid data directory'
    open(newunit=unit,file=trim(model)//"/vision.bin",status="old",action="read",access="stream",form="unformatted")
    inquire(unit=unit,size=bytes)
    if(bytes/=4_8*(features*hidden+hidden*second+second*outputs+hidden+second+outputs))error stop "wrong classifier"
    read(unit)w1,w2,w3,b1,b2,b3
    close(unit)
    open(newunit=unit,file=trim(dataset)//"/images",status="old",action="read",access="stream",form="unformatted")
    inquire(unit=unit,size=bytes)
    if(bytes/=70000_8*features)error stop "expected 70000 images"
    allocate(pixels(features,n))
    read(unit,pos=1+60000*features)pixels
    close(unit)
    input=real(iand(int(pixels),255),4)*(1.0_4/255)
    deallocate(pixels)
    open(newunit=unit,file=trim(dataset)//"/labels",status="old",action="read",access="stream",form="unformatted")
    inquire(unit=unit,size=bytes)
    if(bytes/=70000)error stop "expected 70000 labels"
    read(unit,pos=60001)labels
    close(unit)
    if(any(labels<0).or.any(labels>=outputs))error stop "incorrect label"
  else
    call fill(input,13)
    call fill(w1,101)
    call fill(w2,117)
    call fill(w3,125)
    b1=[(real(mod(i*37,61)-30,4)/64, i=1,hidden)]
    b2=[(real(mod(i*41,67)-33,4)/64, i=1,second)]
    b3=[(real(mod(i*43,71)-35,4)/64, i=1,outputs)]
    labels=-1
  end if
  g=n/10
  allocate(a(hidden,g),b(second,g),result(outputs,g),h1(hidden,g),h2(second,g),scores(outputs,g))
  allocate(character(n)::classes)
  observations=0;total=0
#ifdef FPP_CPU_TRACE
  print '(a)',"BACKEND host verification of NVVM thread IR (CUDA device absent)"
  if(.not.real_inputs)then
    do i=1,49
      call expect_status(i)
      rc=infer_mnist(files,input(:,:batch),w1,w2,w3,b1,b2,b3,scores,128,0,h1,h2)
      call inspect_calls(rc,1,.true.)
    end do
    print '(a)',"PASS 49 failure positions and balanced resource release"
  end if
#else
  print '(a)',"BACKEND CUDA Driver API"
#endif
  do t=1,10
    width=sizes(mod(t-1+shift,10)+1)
    first=(t-1)*g+1;last=t*g
    call ordered(input(:,first:last),w1,b1,a,.true.)
    call ordered(a,w2,b2,b,.true.)
    call ordered(b,w3,b3,result,.false.)
    scores=-133.25
    h1=-133.25;h2=-133.25
#ifdef FPP_CPU_TRACE
    call expect_status(0)
#endif
#ifdef FPP_CUDA_PROFILE
    call system_clock(clock_start,rate)
#endif
    rc=infer_mnist(files,input(:,first:last),w1,w2,w3,b1,b2,b3,scores,width,0,h1,h2)
#ifdef FPP_CUDA_PROFILE
    call system_clock(clock_finish)
    if(rate<1.or.clock_finish<=clock_start)error stop "invalid timing"
    if(rc==0)print '(a,3(1x,i0))',"HOST_CLOCK",t,clock_finish-clock_start,rate
#endif
    if(rc/=0)then
      print '(a,i0)',"Driver status ",rc
      error stop 'classifier launch failed'
    end if
#ifdef FPP_CPU_TRACE
    call inspect_calls(rc,g/batch,.true.)
#endif
    errors=diff(a,h1)+diff(b,h2)+diff(result,scores)
    correct=0
    do i=1,g
      classification=maxloc(scores(:,i),dim=1)-1
      k=first+i-1
      classes(k:k)=achar(48+classification)
      if(classification==labels(k))correct=correct+1
    end do
    total=total+correct
    observations=observations+g*(hidden+second+outputs)
    print '(a,6(1x,i0))',"SLICE",t,width,g,g*(hidden+second+outputs),errors,correct
    if(errors/=0)error stop "different intermediate or output bits"
    if(t==1)then
#ifdef FPP_CPU_TRACE
      call expect_status(0)
#endif
      scores=-133.25
      rc=infer_mnist(files,input(:,first:last),w1,w2,w3,b1,b2,b3,scores,128,0)
      if(rc/=0)error stop "compact transfer failed"
      if(diff(result,scores)/=0)error stop "compact output mismatch"
#ifdef FPP_CPU_TRACE
      call inspect_calls(rc,g/batch,.false.)
#endif
      print '(a)',"PASS optional hidden copies disabled"
    end if
  end do
  print '(a,3(1x,i0))',"TOTAL",n,observations,total
  print '(a)',"CLASSES "//classes
contains
  subroutine fill(x,seed)
    real(4),intent(out)::x(:,:)
    integer,intent(in)::seed
    integer row,col
    do col=1,size(x,2)
      do row=1,size(x,1)
        x(row,col)=real(mod(19*row+53*col+mod(row*col,seed),127)-63,4)/512
      end do
    end do
  end subroutine

  subroutine ordered(x,w,bias,y,rectified)
    real(4),contiguous,intent(in)::x(:,:),w(:,:),bias(:)
    real(4),contiguous,intent(out)::y(:,:)
    logical,intent(in)::rectified
    integer j,row
    do row=1,size(x,2)
      y(:,row)=0
      do j=1,size(x,1)
        y(:,row)=y(:,row)+x(j,row)*w(:,j)
      end do
      y(:,row)=y(:,row)+bias
      if(rectified)y(:,row)=max(0.0_4,y(:,row))
    end do
  end subroutine

  integer function diff(x,y)result(m)
    real(4),contiguous,intent(in)::x(:,:),y(:,:)
    integer i,j
    m=0
    do j=1,size(x,2)
      do i=1,size(x,1)
        if(transfer(x(i,j),0)/=transfer(y(i,j),0))m=m+1
      end do
    end do
  end function
end program
