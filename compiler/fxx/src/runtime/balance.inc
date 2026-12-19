! Power-of-two inner diagonal scaling, X=A*D, Y=D^{-1}*B.
! Choose the nearest balancing exponent with ties towards zero. If any
! nonzero entry would leave the normal range, use the ordered fallback.
integer,intent(in)::m,k,n
real(wp),intent(in)::a(m,k),b(k,n)
real(wp),intent(out)::x(m,k),y(k,n)
logical,intent(out)::safe
integer j,t,shift(k)
real(wp)am(k),bm(k),v
safe=.false.
am=0;bm=0
do t=1,k
  do j=1,m
    v=abs(a(j,t))
    if(ibits(transfer(real(v,8),0_8),52,11)==2047)return
    am(t)=max(am(t),v)
  end do
end do
do j=1,n
  do t=1,k
    v=abs(b(t,j))
    if(ibits(transfer(real(v,8),0_8),52,11)==2047)return
    bm(t)=max(bm(t),v)
  end do
end do
do t=1,k
  shift(t)=0
  if(am(t)>0.and.bm(t)>0)shift(t)=(exponent(bm(t))-exponent(am(t)))/2
  if(am(t)>0.and.exponent(am(t))+shift(t)>maxexponent(v)-2)return
  if(bm(t)>0.and.exponent(bm(t))-shift(t)>maxexponent(v)-2)return
end do
do t=1,k
  do j=1,m
    v=a(j,t)
    if(v/=0.and.exponent(v)+shift(t)<minexponent(v))return
    x(j,t)=scale(v,shift(t))
  end do
end do
do j=1,n
  do t=1,k
    v=b(t,j)
    if(v/=0.and.exponent(v)-shift(t)<minexponent(v))return
    y(t,j)=scale(v,-shift(t))
  end do
end do
safe=.true.
