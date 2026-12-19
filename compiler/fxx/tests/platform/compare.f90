! Compare freshly emitted Fortran with its reference. Only normalize CRLF.
program compare_generated
  implicit none
  character(:),allocatable :: first,second
  integer :: left,right
  if(command_argument_count()/=2)stop 2,quiet=.true.
  call read_normalized(1,first,left)
  call read_normalized(2,second,right)
  if(left/=right)stop 1,quiet=.true.
  if(first(:left)/=second(:right))stop 1,quiet=.true.
contains
  subroutine read_normalized(arg,data,n)
    integer,intent(in)::arg
    integer,intent(out)::n
    character(:),allocatable,intent(out)::data
    character(512) :: path
    integer :: rc,fd,i,k
    call get_command_argument(arg,path,status=rc)
    if(rc/=0)stop 2,quiet=.true.
    open(newunit=fd,file=trim(path),form='unformatted',access='stream',status='old',action='read',iostat=rc)
    if(rc/=0)stop 2,quiet=.true.
    inquire(unit=fd,size=k,iostat=rc)
    if(rc/=0)stop 2,quiet=.true.
    if(k<1.or.k>16777216)stop 2,quiet=.true.
    allocate(character(k)::data)
    read(fd,iostat=rc)data
    if(rc/=0)stop 2,quiet=.true.
    close(fd)
    n=0
    do i=1,k
      if(data(i:i)==achar(13).and.i<k)then
        if(data(i+1:i+1)==achar(10))cycle
      end if
      n=n+1
      data(n:n)=data(i:i)
    end do
  end subroutine
end program
