! Checked loop versioning for row-major signed 32-bit flat lists.
! Reject a fast path before the first write unless ALL mathematical prefix
! sums, products, index expressions and storage accesses are representable.
logical function fpp_i32_product(a,b,c,rows,dim,cols,accumulate) result(used)
  type(fpp_store),intent(in) :: a,b
  type(fpp_store),intent(inout) :: c
  integer(8),intent(in) :: rows,dim,cols
  logical,intent(in) :: accumulate
  integer(8) :: left,right,initial
  integer(8),parameter :: top=2147483647_8
  used=.false.
  if(min(rows,dim,cols)<=0.or.max(rows,dim,cols)>=top)return
  if(rows*dim>a%n.or.dim*cols>b%n.or.rows*cols>c%n)return
  if(.not.allocated(a%iv32).or..not.allocated(b%iv32).or..not.allocated(c%iv32))return
  left=fpp_i32_bound(a%iv32,int(rows*dim))
  right=fpp_i32_bound(b%iv32,int(dim*cols))
  initial=0
  if(accumulate)initial=fpp_i32_bound(c%iv32,int(rows*cols))
  ! Each magnitude is at most 2**31, so the multiply itself fits int64.
  ! Divide the available headroom first to avoid a three-factor overflow.
  if(initial>top)return
  if(left*right>(top-initial)/dim)return
  call fpp_i32_loop(a%iv32,b%iv32,c%iv32,int(rows),int(dim),int(cols),accumulate)
  used=.true.
end function

pure integer(8) function fpp_i32_bound(a,n) result(bound)
  integer,intent(in) :: n
  integer(4),intent(in) :: a(n)
  integer(4) :: lo,hi
  integer :: j
  lo=0;hi=0
  do j=1,n
    lo=min(lo,a(j))
    hi=max(hi,a(j))
  end do
  ! Widen before negating the most negative representable value.
  bound=max(-int(lo,8),int(hi,8))
end function

subroutine fpp_i32_loop(a,b,c,m,k,n,accumulate)
  integer,intent(in) :: m,k,n
  integer(4),intent(in) :: a(k,m),b(n,k)
  integer(4),intent(inout) :: c(n,m)
  logical,intent(in) :: accumulate
  integer :: i,j,l
  integer(4) :: x,s
  if(accumulate)then
    do i=1,m
      do l=1,k
        x=a(l,i)
        do j=1,n
          c(j,i)=c(j,i)+x*b(j,l)
        end do
      end do
    end do
  else
    do i=1,m
      ! Sixteen independent column accumulators. Every contributing
      ! product still enters its output in increasing reduction order.
      block
        integer(4) :: sums(16)
        do j=1,n-15,16
          sums=0
          do l=1,k
            sums=sums+a(l,i)*b(j:j+15,l)
          end do
          c(j:j+15,i)=sums
        end do
      end block
      do j=n-mod(n,16)+1,n
        s=0
        do l=1,k
          s=s+a(l,i)*b(j,l)
        end do
        c(j,i)=s
      end do
    end do
  end if
end subroutine
