  ! Row-oriented general elimination with partial pivoting. The matrix's
  ! last F++ dimension is contiguous. Combine the row and RHS updates.
  integer(c_int) function lu(a,na,b,n,x,nout) bind(c,name="fpp_dense64") result(rc)
    integer(c_size_t),value::na,n,nout
    real(dp),intent(in)::a(*),b(*)
    real(dp),intent(out)::x(*)
    real(dp),allocatable::u(:,:)
    integer m,i,j,k,best,stat,first,last,t
    real(dp) bound,pivot,w,factor,a1,a2,a3,a4
    rc=invalid_shape
    if(n<1.or.n>huge(1).or.n/=nout)return
    if(na/=n*n.or.na>huge(1))return
    m=int(n)
    rc=invalid_input
    if(.not.all(ieee_is_finite(b(:m))))return
    allocate(u(m,m),stat=stat)
    rc=no_memory
    if(stat/=0)return
    rc=invalid_input
    bound=0.0_dp
    do i=1,m
      do j=1,m
        w=a((i-1)*m+j)
        if(.not.ieee_is_finite(w))return
        u(j,i)=w
        bound=max(bound,abs(w))
      end do
    end do
    bound=real(m,dp)*epsilon(1.0_dp)*bound
    x(:m)=b(:m)
    rc=bad_pivot
    ! Four pivots share a pass over each trailing row. The pivot search
    ! sees updated panel columns. When a pivot row is selected, bring its
    ! remaining columns up to date before any later row can consume them.
    ! Preserve the subtract order of ordinary partial pivoting throughout.
    do first=1,m,4
      last=min(m,first+3)
      do k=first,last
        best=k
        pivot=abs(u(k,k))
        do i=k+1,m
          if(abs(u(k,i))>pivot)then
            pivot=abs(u(k,i))
            best=i
          end if
        end do
        if(pivot<=bound.or..not.ieee_is_finite(pivot))return
        if(best/=k)then
          ! Earlier columns in this panel hold pending multipliers.
          do j=first,m
            w=u(j,best)
            u(j,best)=u(j,k)
            u(j,k)=w
          end do
          w=x(k)
          x(k)=x(best)
          x(best)=w
        end if
        do t=first,k-1
          factor=u(t,k)
          do j=last+1,m
            u(j,k)=u(j,k)-factor*u(j,t)
          end do
        end do
        pivot=u(k,k)
        do i=k+1,m
          factor=u(k,i)/pivot
          u(k,i)=factor
          do j=k+1,last
            u(j,i)=u(j,i)-factor*u(j,k)
          end do
          x(i)=x(i)-factor*x(k)
        end do
      end do
      if(last==m)exit
      do i=last+1,m
        a1=u(first,i)
        a2=u(first+1,i)
        a3=u(first+2,i)
        a4=u(last,i)
        do j=last+1,m
          w=u(j,i)-a1*u(j,first)
          w=w-a2*u(j,first+1)
          w=w-a3*u(j,first+2)
          u(j,i)=w-a4*u(j,last)
        end do
      end do
    end do
    do i=m,1,-1
      w=x(i)
      do j=i+1,m
        w=w-u(j,i)*x(j)
      end do
      x(i)=w/u(i,i)
    end do
    if(.not.all(ieee_is_finite(x(:m))))return
    rc=0
  end function
