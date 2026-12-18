! Generate independent ternary probes, plus one fractional value per partition.
program probe
  use iso_fortran_env,only:real32,int64
  implicit none
  character(1024)file
  character(12) arg
  integer::i,j,id
  integer(int64)::state
  real(real32)::x(1024,1024)
  call get_command_argument(2,arg)
  read(arg,*)id
  call get_command_argument(1,file)
  state=100+id
  do j=1,1024
    do i=1,1024
      state=mod(state*48271_int64,2147483647_int64)
      x(i,j)=real(mod(state,3_int64)-1,real32)
    end do
  end do
  if(id==1)x=0
  if(id==2)x=1
  if(id==3)x=-1
  if(id==4)x(1,1)=.125
  if(id==5)x(512,128)=.125
  if(id==6)x(1024,1024)=.125
  open(11,file=trim(file),form='unformatted',access='stream',status='replace')
  write(11)x
  close(11)
end program
