! Session state is local to one private REPL directory and compiler process family.
! The on-disk representation is not a cross-version data exchange format.
subroutine checkpoint_string(fd,text)
  integer,intent(in)::fd
  character(*),intent(in)::text
  write(fd)len(text)
  if(len(text)>0)write(fd)text
end subroutine
subroutine restore_string(fd,text)
  integer,intent(in)::fd
  character(:),allocatable,intent(out)::text
  integer n,rc
  read(fd)n
  if(n<0.or.n>fpp_text_max)error stop "REPL invalid text length"
  allocate(character(n)::text,stat=rc)
  if(rc/=0)error stop "REPL string allocation"
  if(n>0)read(fd)text
end subroutine
subroutine state_schema(fd,expected,writing)
  integer,intent(in)::fd
  character(*),intent(in)::expected
  logical,intent(in)::writing
  character(:),allocatable::saved
  integer n
  if(writing)then
    call checkpoint_string(fd,expected)
  else
    read(fd)n
    if(n/=len(expected))error stop "REPL state layout changed, use :reset"
    allocate(character(n)::saved)
    if(n>0)read(fd)saved
    if(saved/=expected)error stop "REPL state layout changed, use :reset"
  end if
end subroutine
