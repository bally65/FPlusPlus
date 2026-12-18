program data
  use iso_fortran_env,only:int64,real32
  implicit none
  integer::m,n,k,u,kind
  integer(int64)::seed
  character(1024)::file
  call get_command_argument(1,file)
  read(*,*)m,k,n,seed,kind
  call write_array('.w',k*n)
  call write_array('.x',m*k)
contains
  subroutine write_array(ext,num)
    character(*),intent(in)::ext
    integer,intent(in)::num
    integer j
    real(real32),allocatable::a(:)
    allocate(a(num))
    do j=1,num
      seed=mod(seed*48271_int64,2147483647_int64)
      a(j)=real(mod(seed,2000001_int64)-1000000,real32)/1000003.0_real32
      if(kind==1)a(j)=real(mod(seed,3_int64)-1,real32)*0.25
    end do
    open(newunit=u,file=trim(file)//ext,access='stream',form='unformatted',status='replace')
    write(u)a
    close(u)
  end subroutine
end program
