! Count rows and fields, enforcing a positive rectangular numeric shape.
! read_table checks every token and rechecks the complete shape before returning.
subroutine csv_extents(path,dims,line)
  use iso_fortran_env,only:iostat_end,iostat_eor
  character(*),intent(in)::path
  integer(8),intent(out)::dims(2)
  integer,intent(in)::line
  character(65536)row
  integer fd,rc,width,n,j
  call check_path(path,line)
  open(newunit=fd,file=path,status="old",action="read",iostat=rc)
  if(rc/=0)call fpp_error("cannot open input CSV",line)
  dims=0
  do
    read(fd,"(a)",advance="no",iostat=rc,size=n)row
    if(rc==iostat_end)exit
    if(rc/=iostat_eor)call fpp_error("invalid CSV row or row exceeds 65535 bytes",line)
    if(n>0)then
      if(row(n:n)==achar(13))n=n-1
    end if
    if(n==0)call fpp_error("empty CSV row",line)
    width=1
    do j=1,n
      if(row(j:j)==',')width=width+1
    end do
    if(dims(1)==0)dims(2)=width
    if(dims(2)/=width)call fpp_error("wrong number of CSV columns",line)
    dims(1)=dims(1)+1
    if(dims(1)>fpp_tensor_max/dims(2))call fpp_error("tensor element limit",line)
  end do
  close(fd)
  if(dims(1)==0)call fpp_error("empty input CSV",line)
end subroutine
