! Independent 64-bit products and dot sums. Write row-major signed 32-bit cells.
program cell_reference
  use iso_fortran_env, only: int32, int64
  implicit none
  integer :: n,i,j,unit
  integer(int64) :: seed,total
  integer(int64),allocatable :: left(:,:),right(:,:)
  integer(int32),allocatable :: row(:)
  character(20) :: arg
  character(1024) :: path
  call get_command_argument(1,arg)
  call get_command_argument(2,path)
  read(arg,*)n
  if(n<1.or.n>2048)error stop "test size"
  allocate(left(n,n),right(n,n),row(n))
  seed=42
  do i=1,n
    do j=1,n
      left(j,i)=next()
    end do
  end do
  do i=1,n
    do j=1,n
      right(i,j)=next()
    end do
  end do
  open(newunit=unit,file=trim(path),access="stream",form="unformatted",status="new")
  do i=1,n
    do j=1,n
      total=dot_product(left(:,i),right(:,j))
      if(total<0.or.total>huge(0_int32))error stop "out of range"
      row(j)=int(total,int32)
    end do
    write(unit)row
  end do
  close(unit)
contains
  integer(int64) function next()
    seed=mod(seed*1103515245_int64+12345_int64,2147483648_int64)
    next=mod(shiftr(seed,16),1000_int64)
  end function
end program
