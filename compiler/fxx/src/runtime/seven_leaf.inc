! Strict, ordered native leaf used by both seven-product variants.
integer,intent(in)::m,k,n,lda,ldb,ldc
real(wp),intent(in)::a(lda,*),b(ldb,*)
real(wp),intent(inout)::c(ldc,*)
logical,intent(in)::accumulate
integer,parameter::height=merge(8,16,wp==4),width=merge(8,2,wp==4)
integer i,j,t,r,h,mend,nend
real(wp)tile(height,width),v(height),u
mend=m-mod(m,height);nend=n-mod(n,width)
do j=1,nend,width
  do i=1,mend,height
    tile=0
    do t=1,k
      v=a(i:i+height-1,t)
      do r=1,width
        do h=1,height
          tile(h,r)=tile(h,r)+v(h)*b(t,j+r-1)
        end do
      end do
    end do
    if(accumulate)then
      c(i:i+height-1,j:j+width-1)=c(i:i+height-1,j:j+width-1)+tile
    else
      c(i:i+height-1,j:j+width-1)=tile
    end if
  end do
end do
do j=1,n
  do i=merge(mend+1,1,j<=nend),m
    u=0
    do t=1,k
      u=u+a(i,t)*b(t,j)
    end do
    if(accumulate)u=u+c(i,j)
    c(i,j)=u
  end do
end do
