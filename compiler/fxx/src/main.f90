program compiler
  use parser
  use lower
  use llvm
  implicit none
  character(1024) :: host,device
  integer :: rc
  if(command_argument_count()/=4)error stop 'expected file mode host device'
  call get_command_argument(1,filename,status=rc)
  if(rc/=0)error stop 'path too long'
  call get_command_argument(2,target)
  call get_command_argument(3,host,status=rc)
  if(rc/=0)error stop 'path too long'
  call get_command_argument(4,device,status=rc)
  if(rc/=0)error stop 'path too long'
  library=target=='kernel'.or.target=='ir'.or.target=='split'
  if(target=='object'.or.target=='adaptive')library=.true.
  call parse()
  call plan()
  if(target=='split'.or.target=='adaptive')then
    call split_shape(trim(device)//'.shape')
  end if
  if(target=='object')then
    if(direct_map())then
      call emit_ir(trim(host))
      open(newunit=rc,file=trim(device)//'.direct',status='replace')
      close(rc)
      stop
    end if
  end if
  if(target=="ir")then
    call emit_ir(trim(host))
  else
    call emit(trim(host),trim(device))
  end if
contains
  subroutine split_shape(file)
    character(*),intent(in)::file
    integer a,b,m,k,n,nc,ng,na,u
    if(nin/=2.or.v(outid)%op/='matmul')call fail('hybrid expects export(x @ w) and two FP32 inputs')
    a=inputs(1);b=inputs(2)
    if(v(outid)%a/=a.or.v(outid)%b/=b.or.v(outid)%prec/=4)call fail('hybrid requires input X then W')
    m=v(a)%d(1);k=v(a)%d(2);n=v(b)%d(2)
    if(m<256.or.mod(m,64)/=0.or.mod(n,128)/=0.or.n<128.or.mod(k,16)/=0.or.k>2048) &
      call fail('hybrid needs M>=256, M/64 N/128 K/16 up to 2048')
    nc=max(16,16*(m/1024));ng=64*(m/256);na=m-nc-ng
    if(target=='adaptive')then
      nc=16
      ng=0
      na=max(32,16*(m/512))
      if(k*n<1024*1024)na=128
    end if
    open(newunit=u,file=file,status='replace')
    write(u,'(6(i0,1x))')m,k,n,nc,ng,na
    close(u)
    v(a)%d(1)=nc;v(a)%n=k*nc
    v(outid)%d(1)=nc;v(outid)%n=n*nc
  end subroutine
end program
