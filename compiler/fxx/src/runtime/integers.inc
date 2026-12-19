! Signed arithmetic is widened before each check. No wrap on overflow.
integer(8) function narrow_i(x,width,line) result(z)
  integer(16),intent(in)::x
  integer,intent(in)::width,line
  integer(16)limit
  limit=shiftl(1_16,8*width-1)
  if(x < -limit .or. x >= limit)call fpp_error("integer overflow",line)
  z=int(x,8)
end function
integer(8) function integral_i(x,width,line) result(z)
  real(8),intent(in)::x
  integer,intent(in)::width,line
  real(8)lim
  lim=scale(1.0_8,8*width-1)
  if(ibits(transfer(x,0_8),52,11)==2047)call fpp_error("nonfinite integer conversion",line)
  if(x< -lim.or.x>=lim)call fpp_error("integer overflow",line)
  if(x/=aint(x))call fpp_error("fractional integer conversion",line)
  z=int(x,8)
end function
integer(8) function decimal_i(text,width,line)result(z)
  character(*),intent(in)::text
  integer,intent(in)::width,line
  integer i,io
  character(:),allocatable::raw
  raw=trim(adjustl(text));i=1
  if(len(raw)==0)call fpp_error("expected decimal integer",line)
  if(index("+-",raw(1:1))/=0)i=2
  if(i>len(raw).or.verify(raw(i:),"0123456789")/=0)call fpp_error("expected decimal integer",line)
  read(raw,*,iostat=io)z
  if(io/=0)call fpp_error("integer overflow",line)
  z=narrow_i(int(z,16),width,line)
end function
integer(8) function checked_i(op,x,y,width,line) result(z)
  integer,intent(in)::op,width,line
  integer(8),intent(in)::x,y
  integer(16)a,b,val
  integer bits
  a=int(x,16);b=int(y,16);bits=width*8
  select case(op)
  case(1)
    val=a+b
  case(2)
    val=a-b
  case(3)
    val=a*b
  case(4,5)
    if(y==0)call fpp_error("integer division by zero",line)
    val=modulo(a,b)
    if(op==4)val=(a-val)/b
  case(6)
    z=iand(x,y);return
  case(7)
    z=ior(x,y);return
  case(8)
    z=ieor(x,y);return
  case(9:11)
    if(y<0.or.y>=bits)call fpp_error("shift count out of range",line)
    if(op==11)then
      z=shifta(x,int(y))
    else
      z=ibits(x,0,bits)
      if(op==9)z=ibits(shiftl(z,int(y)),0,bits)
      if(op==10)z=shiftr(z,int(y))
      if(bits<64)z=shifta(shiftl(z,64-bits),64-bits)
    end if
    return
  case(12)
    z=min(x,y);return
  case(13)
    z=max(x,y);return
  case default
    error stop "internal integer operation"
  end select
  z=narrow_i(val,width,line)
end function
