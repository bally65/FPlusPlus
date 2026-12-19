! A fixed workload for comparing ordinary calls, a scoped primary context,
! and one multi-batch call. The three modes copy back every hidden value.
module reuse_work
  use iso_c_binding
  use fpp_cuda, only: infer_mnist
  implicit none
  integer, parameter :: n=1000, batch=100
  integer, parameter :: widths(*)=[32,48,64,96,128,160,192,224,256,512]
  character(4096) :: files(3)
  real(c_float) :: x(784,n),w1(512,784),w2(256,512),w3(10,256)
  real(c_float) :: b1(512),b2(256),b3(10)
  real(c_float) :: r1(512,n),r2(256,n),r3(10,n),h1(512,n),h2(256,n),scores(10,n)
  integer :: requests,chunk,width
  integer(c_int64_t) :: inner
contains
  subroutine fill(a,seed)
    real(c_float),intent(out)::a(:,:)
    integer,intent(in)::seed
    integer i,j
    do j=1,size(a,2)
      do i=1,size(a,1)
        a(i,j)=real(mod(19*i+53*j+mod(i*j,seed),127)-63,c_float)/512
      end do
    end do
  end subroutine

  subroutine reference(a,w,bias,y,relu)
    real(c_float),contiguous,intent(in)::a(:,:),w(:,:),bias(:)
    real(c_float),contiguous,intent(out)::y(:,:)
    logical,intent(in)::relu
    integer i,j
    do j=1,size(a,2)
      y(:,j)=0
      do i=1,size(a,1)
        y(:,j)=y(:,j)+a(i,j)*w(:,i)
      end do
      y(:,j)=y(:,j)+bias
      if(relu)y(:,j)=max(0.0_c_float,y(:,j))
    end do
  end subroutine

  subroutine prepare()
    integer i
    call fill(x,13)
    call fill(w1,101)
    call fill(w2,117)
    call fill(w3,125)
    b1=[(real(mod(i*37,61)-30,c_float)/64, i=1,512)]
    b2=[(real(mod(i*41,67)-33,c_float)/64, i=1,256)]
    b3=[(real(mod(i*43,71)-35,c_float)/64, i=1,10)]
    call reference(x,w1,b1,r1,.true.)
    call reference(r1,w2,b2,r2,.true.)
    call reference(r2,w3,b3,r3,.false.)
  end subroutine

  integer function differences(a,b)
    real(c_float),contiguous,intent(in)::a(:,:),b(:,:)
    integer i,j
    differences=0
    do j=1,size(a,2)
      do i=1,size(a,1)
        if(transfer(a(i,j),0_c_int32_t)/=transfer(b(i,j),0_c_int32_t))differences=differences+1
      end do
    end do
  end function

  integer(c_int) function run_requests() result(rc)
    integer j,lo,hi
    integer(c_int64_t) :: started,finished
    call system_clock(started)
    rc=-1
    do j=1,requests
      lo=1+(j-1)*chunk
      hi=j*chunk
      rc=infer_mnist(files,x(:,lo:hi),w1,w2,w3,b1,b2,b3,scores(:,lo:hi),width,0,h1(:,lo:hi),h2(:,lo:hi))
      if(rc/=0)return
    end do
    call system_clock(finished)
    inner=finished-started
  end function

#ifdef FPP_CPU_TRACE
  integer(c_int) function failed_work()
    failed_work=7921
  end function
#endif
end module

program compare_contexts
  use reuse_work
  use fpp_cuda, only: with_primary_context
#ifdef FPP_CPU_TRACE
  use cpu_driver_fixture, only: expect_status,inspect_calls
#endif
  implicit none
  integer i,trial,k,mode,errors,stat
  integer(c_int) :: rc
  integer(c_int64_t) :: started,finished,rate
  character(4096) folder
  character(12) arg
  character(n) classes
  if(command_argument_count()/=2)error stop "expected PTX folder and trial number"
  call get_command_argument(1,folder,status=stat)
  if(stat/=0.or.len_trim(folder)<1.or.len_trim(folder)>4000)error stop "invalid PTX directory"
  call get_command_argument(2,arg,status=stat)
  if(stat/=0.or.verify(trim(arg),"0123456789")/=0.or.len_trim(arg)>2)error stop "invalid trial"
  read(arg,*,iostat=stat)trial
  if(stat/=0)error stop "invalid trial"
  if(trial<1.or.trial>30)error stop "trial out of range"
  do i=1,3
    files(i)=trim(folder)//"/layer"//achar(48+i)//".ptx"
  end do
  width=widths(1+mod(trial-1,size(widths)))
  call prepare()
#ifdef FPP_CPU_TRACE
  print '(a)',"BACKEND host-only"
  requests=1
  chunk=batch
  do i=1,53
    call expect_status(i)
    rc=with_primary_context(0_c_int,run_requests)
    call inspect_calls(rc,1,.true.,1,.true.)
  end do
  call expect_status(4)
  rc=with_primary_context(0_c_int,failed_work)
  if(rc/=7921)error stop "failure from work lost during release"
  call expect_status(0)
  if(with_primary_context(-1_c_int,failed_work)/=-1)error stop "negative ordinal"
  print '(a)',"PASS 53 injected errors, cleanup precedence and negative ordinal"
#else
  print '(a)',"BACKEND CUDA Driver API"
#endif
  do k=1,3
    ! For each width all methods appear once in each position over 30 trials.
    mode=mod(k-1+trial-1,3)
    requests=merge(1,n/batch,mode==2)
    chunk=n/requests
    h1=-133.25
    h2=-133.25
    scores=-133.25
    inner=0
#ifdef FPP_CPU_TRACE
    call expect_status(0)
#endif
    call system_clock(started,rate)
    if(mode==1)then
      rc=with_primary_context(0_c_int,run_requests)
    else
      rc=run_requests()
    end if
    call system_clock(finished)
    if(rc/=0)then
      print '(a,1x,i0)',"DRIVER_ERROR",rc
      error stop "CUDA request failed"
    end if
    if(rate<1.or.inner<=0.or.finished-started<inner)error stop "invalid clock"
#ifdef FPP_CPU_TRACE
    call inspect_calls(rc,n/batch,.true.,requests,mode==1)
#endif
    errors=differences(r1,h1)+differences(r2,h2)+differences(r3,scores)
    if(errors/=0)error stop "FP32 result mismatch"
    do i=1,n
      classes(i:i)=achar(47+maxloc(scores(:,i),dim=1))
    end do
    print '(a,10(1x,i0))',"RESULT",trial,k,mode,width,requests,finished-started,inner,rate,n*(512+256+10),errors
    print '(a)',"CLASSES "//classes
  end do
end program
