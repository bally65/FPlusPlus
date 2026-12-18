! Choose a larger Core ML tile only for weights eligible for exact half sums.
program capacity
  use iso_fortran_env,only:real32,int64
  implicit none
  integer m,k,n,c,g,h,u,ios
  character(32) override
  integer(int64) bytes
  character(4096)shape,path
  real(real32),allocatable::w(:)
  call get_command_argument(1,shape)
  call get_command_argument(2,path)
  open(newunit=u,file=trim(shape),status='old');read(u,*)m,k,n,c,g,h;close(u)
  call get_environment_variable('FPP_ANE_ROWS',override,status=ios)
  if(ios==0.and.len_trim(override)>0)then
    read(override,*,iostat=ios)h
    if(ios/=0)error stop 'expected integer FPP_ANE_ROWS'
    if(h<16.or.mod(h,16)/=0.or.h>m-32)error stop 'invalid FPP_ANE_ROWS'
    open(newunit=u,file=trim(shape),status='replace')
    write(u,'(6(i0,1x))')m,k,n,c,g,h
    close(u)
    stop
  end if
  if(k>512)stop
  allocate(w(n*k))
  open(newunit=u,file=trim(path),status='old',form='unformatted',access='stream')
  inquire(unit=u,size=bytes)
  if(bytes/=4_int64*n*k)error stop 'weight shape mismatch'
  read(u)w
  close(u)
  if(all(w==0.or.abs(w)==0.25.or.abs(w)==0.5))then
    h=3*(m/4)
    open(newunit=u,file=trim(shape),status='replace')
    write(u,'(6(i0,1x))')m,k,n,c,g,h
    close(u)
  end if
end program
