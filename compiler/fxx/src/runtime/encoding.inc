! Binary output is not UTF-8. Only the result of the Base64 conversion is text.
subroutine fpp_one_byte(n,line,out)
  integer(8),intent(in)::n
  integer,intent(in)::line
  character(:),allocatable,intent(out)::out
  if(n<0.or.n>255)call fpp_error("byte value out of range",line)
  out=achar(int(n))
end subroutine

subroutine fpp_to_base64(s,line,out)
  character(*),intent(in)::s
  integer,intent(in)::line
  character(:),allocatable,intent(out)::out
  character(64),parameter::alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
  integer i,j,k,n,r,x,rc
  n=len(s)
  if((n+2_8)/3>fpp_text_max/4)call fpp_error("text byte limit",line)
  allocate(character(int(4*((n+2_8)/3)))::out,stat=rc)
  if(rc/=0)call fpp_error("base64 allocation failed",line)
  j=1
  do i=1,n,3
    r=min(3,n-i+1)
    x=shiftl(iachar(s(i:i)),16)
    if(r>1)x=ior(x,shiftl(iachar(s(i+1:i+1)),8))
    if(r>2)x=ior(x,iachar(s(i+2:i+2)))
    do k=0,r
      rc=ibits(x,18-6*k,6)+1
      out(j+k:j+k)=alphabet(rc:rc)
    end do
    if(r<3)out(j+r+1:j+3)='=='
    j=j+4
  end do
end subroutine

subroutine fpp_decimal(x,digits,line,out)
  real(8),intent(in)::x
  integer(8),intent(in)::digits
  integer,intent(in)::line
  character(:),allocatable,intent(out)::out
  character(350) field
  character(24) fmt
  integer n,rc
  if(digits<0.or.digits>18)call fpp_error("decimal digit count out of range",line)
  if(ibits(transfer(x,0_8),52,11)==2047)call fpp_error("expected finite decimal value",line)
  write(fmt,'("(f350.",i0,")")')digits
  write(field,fmt,round="nearest",decimal="point",sign="suppress",iostat=rc)x
  if(rc/=0.or.index(field,'*')/=0)call fpp_error("decimal formatting failed",line)
  field=adjustl(field)
  n=len_trim(field)
  if(digits==0.and.field(n:n)=='.')n=n-1
  if(n>fpp_text_max)call fpp_error("text byte limit",line)
  out=field(:n)
end subroutine
