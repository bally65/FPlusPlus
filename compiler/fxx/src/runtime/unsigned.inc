! The integer(16) carrier holds both zero and 2**64-1 exactly. An unsigned
! product is checked before multiplication, since it can exceed signed 128.
integer(16) function narrow_u(x,width,line)result(z)
  integer(16),intent(in)::x
  integer,intent(in)::width,line
  if(x<0_16.or.x>=shiftl(1_16,8*width))call fpp_error("unsigned integer overflow",line)
  z=x
end function
integer(16) function integral_u(x,width,line)result(z)
  real(8),intent(in)::x
  integer,intent(in)::width,line
  if(ibits(transfer(x,0_8),52,11)==2047)call fpp_error("nonfinite integer conversion",line)
  if(x<0.or.x>=scale(1.0_8,8*width))call fpp_error("unsigned integer overflow",line)
  if(x/=aint(x))call fpp_error("fractional integer conversion",line)
  z=int(x,16)
end function
integer(16) function decimal_u(text,width,line)result(z)
  character(*),intent(in)::text
  integer,intent(in)::width,line
  character(:),allocatable::raw
  integer i
  raw=trim(adjustl(text));i=1
  if(len(raw)==0)call fpp_error("expected unsigned decimal integer",line)
  if(raw(1:1)=='+')i=2
  if(i>len(raw).or.verify(raw(i:),"0123456789")/=0)call fpp_error("expected unsigned decimal integer",line)
  z=0
  do while(i<=len(raw))
    z=narrow_u(10*z+iachar(raw(i:i))-48,width,line)
    i=i+1
  end do
end function
subroutine unsigned_string(n,text)
  integer(16),intent(in)::n
  character(:),allocatable,intent(out)::text
  character(32)buf
  write(buf,'(i0)')n
  text=trim(buf)
end subroutine
integer(16) function checked_u(op,x,y,width,line)result(z)
  integer,intent(in)::op,width,line
  integer(16),intent(in)::x,y
  integer(16) top,v
  integer bits
  bits=8*width;top=shiftl(1_16,bits)-1
  select case(op)
  case(1)
    v=x+y
  case(2)
    v=x-y
  case(3)
    if(y/=0)then
      if(x>top/y)call fpp_error("unsigned integer overflow",line)
    end if
    v=x*y
  case(4,5)
    if(y==0)call fpp_error("integer division by zero",line)
    if(op==4)then
      v=x/y
    else
      v=mod(x,y)
    end if
  case(6)
    v=iand(x,y)
  case(7)
    v=ior(x,y)
  case(8)
    v=ieor(x,y)
  case(9:11)
    if(y<0.or.y>=bits)call fpp_error("shift count out of range",line)
    if(op==9)then
      v=iand(shiftl(x,int(y)),top)
    else
      v=shiftr(x,int(y))
    end if
  case(12)
    v=x
    if(y<x)v=y
  case(13)
    v=x
    if(y>x)v=y
  case default
    error stop "internal unsigned operation"
  end select
  z=narrow_u(v,width,line)
end function
