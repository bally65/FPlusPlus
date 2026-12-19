! Shortest round-trip decimal, nearest with ties to even. A dyadic value
! and the distances to its rounding boundaries share an exact denominator.
! 40 base-2**30 limbs cover 2**1076 and 17 further decimal digits. A small
! multiplier fits in 30 bits, so no limb product exceeds signed int64.
subroutine fpp_digits_init(a,x)
  integer(8),intent(out)::a(0:40)
  integer(8),intent(in)::x
  a(1)=ibits(x,0,30)
  a(2)=shiftr(x,30)
  a(0)=merge(1,2,a(2)==0)
end subroutine

subroutine fpp_digits_scale(a,by)
  integer(8),intent(inout)::a(0:40)
  integer,intent(in)::by
  integer i,n
  integer(8) carry,value
  n=int(a(0))
  carry=0
  do i=1,n
    value=a(i)*by+carry
    a(i)=ibits(value,0,30)
    carry=shiftr(value,30)
  end do
  if(carry>0)then
    a(0)=n+1
    a(n+1)=carry
  end if
end subroutine

integer function fpp_digits_compare(a,b)result(c)
  integer(8),intent(in)::a(0:40),b(0:40)
  integer k
  c=0
  if(a(0)/=b(0))then
    c=merge(-1,1,a(0)<b(0))
    return
  end if
  do k=int(a(0)),1,-1
    if(a(k)==b(k))cycle
    c=merge(-1,1,a(k)<b(k))
    return
  end do
end function

subroutine fpp_digits_sub(a,b)
  integer(8),intent(inout)::a(0:40)
  integer(8),intent(in)::b(0:40)
  integer k,n
  integer(8) value,borrow
  borrow=0
  n=int(a(0))
  do k=1,n
    value=a(k)-borrow
    if(k<=b(0))value=value-b(k)
    borrow=merge(1,0,value<0)
    a(k)=ibits(value,0,30)
  end do
  do while(n>1)
    if(a(n)/=0)exit
    n=n-1
  end do
  a(0)=n
end subroutine

subroutine fpp_shortest(x,width,line,out,precision)
  real(8),intent(in)::x
  integer,intent(in)::width,line
  integer(8),intent(in),optional::precision
  character(:),allocatable,intent(out)::out
  integer(8) raw,m,r(0:40),s(0:40),lo(0:40),hi(0:40),gap(0:40)
  integer bits,e,bias,ex,power,dec,factor,k,n,d,mid,accept,limit
  logical neg,below,above,up
  character(18) digits
  character(4) exponent
  character(32) word
  limit=16
  if(present(precision))then
    if(precision<1.or.precision>17)call fpp_error("significant digit count out of range",line)
    limit=int(precision)
  end if
  if(width==4)then
    raw=int(transfer(real(x,4),0),8)
    bits=23;bias=127;neg=btest(raw,31)
    ex=int(ibits(raw,23,8))
  else
    raw=transfer(x,0_8)
    bits=52;bias=1023;neg=btest(raw,63)
    ex=int(ibits(raw,52,11))
  end if
  if(ex==2*bias+1)call fpp_error("expected finite decimal value",line)
  m=ibits(raw,0,bits)
  if(ex>0)m=ibset(m,bits)
  if(m==0)then
    word=merge("-0.0","0.0 ",neg)
    if(present(precision))word=merge("-0","0 ",neg)
  else
    e=max(ex,1)-bias-bits
    ! At a normal power of two the previous representable number can
    ! be twice as close. The smallest normal shares its subnormal spacing.
    call fpp_digits_init(r,4*m)
    call fpp_digits_init(s,4_8)
    call fpp_digits_init(lo,merge(1_8,2_8,ex>1.and.m==shiftl(1_8,bits)))
    call fpp_digits_init(hi,2_8)
    accept=merge(-1,0,btest(m,0))
    power=abs(e)
    do while(power>0)
      k=min(power,29)
      factor=shiftl(1,k)
      if(e<0)then
        call fpp_digits_scale(s,factor)
      else
        call fpp_digits_scale(r,factor)
        call fpp_digits_scale(lo,factor)
        call fpp_digits_scale(hi,factor)
      end if
      power=power-k
    end do
    ! Estimate the decimal exponent from the top bit, then normalize
    ! by exact comparisons. 78913 / 2**18 approximates log10(2).
    dec=shifta((e+63-leadz(m))*78913,18)
    power=abs(dec)
    do while(power>0)
      k=min(power,9)
      factor=10**k
      if(dec>=0)then
        call fpp_digits_scale(s,factor)
      else
        call fpp_digits_scale(r,factor)
        call fpp_digits_scale(lo,factor)
        call fpp_digits_scale(hi,factor)
      end if
      power=power-k
    end do
    do while(fpp_digits_compare(r,s)<0)
      call fpp_digits_scale(r,10)
      call fpp_digits_scale(lo,10)
      call fpp_digits_scale(hi,10)
      dec=dec-1
    end do
    do
      gap(0:s(0))=s(0:s(0))
      call fpp_digits_scale(gap,10)
      if(fpp_digits_compare(r,gap)<0)exit
      s(0:gap(0))=gap(0:gap(0))
      dec=dec+1
    end do
    n=0
    do
      d=0
      do while(fpp_digits_compare(r,s)>=0)
        call fpp_digits_sub(r,s)
        d=d+1
      end do
      n=n+1
      if(n>17.or.d>9)call fpp_error("decimal interval did not converge",line)
      digits(n:n)=achar(48+d)
      gap(0:s(0))=s(0:s(0))
      call fpp_digits_sub(gap,r)
      if(present(precision))then
        below=n==limit.or.(r(0)==1.and.r(1)==0)
        above=below
      else
        below=fpp_digits_compare(r,lo)<=accept
        above=fpp_digits_compare(gap,hi)<=accept
      end if
      if(below.or.above)exit
      call fpp_digits_scale(r,10)
      call fpp_digits_scale(lo,10)
      call fpp_digits_scale(hi,10)
    end do
    up=above
    if(below.and.above)then
      mid=fpp_digits_compare(r,gap)
      up=mid>0.or.(mid==0.and.mod(d,2)==1)
    end if
    if(up)then
      do while(n>0)
        if(digits(n:n)/='9')exit
        n=n-1
      end do
      if(n==0)then
        n=1;digits(1:1)='1';dec=dec+1
      else
        digits(n:n)=achar(iachar(digits(n:n))+1)
      end if
    end if
    do while(n>1)
      if(digits(n:n)/='0')exit
      n=n-1
    end do
    if(dec< -4.or.dec>=limit)then
      write(exponent,'(ss,i0.2)')abs(dec)
      word=digits(:1)
      if(n>1)word=digits(:1)//'.'//digits(2:n)
      word=trim(word)//merge('e-','e+',dec<0)//trim(exponent)
    else if(dec<0)then
      word="0."//repeat("0",-dec-1)//digits(:n)
    else if(dec+1>=n)then
      word=digits(:n)//repeat("0",dec+1-n)
      if(.not.present(precision))word=trim(word)//".0"
    else
      word=digits(:dec+1)//"."//digits(dec+2:n)
    end if
    if(neg)word="-"//trim(word)
  end if
  if(len_trim(word)>fpp_text_max)call fpp_error("text byte limit",line)
  out=trim(word)
end subroutine
