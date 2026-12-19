! One-level seven-product algorithms for general rectangular matrices.
! The caller supplies three temporary quadrants and a leaf multiplication.
! m, k, n refer to the underlying column-major view. An odd fringe is exact
! in the algebraic sense and is never padded or silently dropped.
integer,intent(in)::m,k,n,variant
real(wp),intent(in)::a(m,k),b(k,n)
real(wp),intent(inout)::c(m,n)
real(wp),intent(inout)::x(m/2,k/2),y(k/2,n/2),p(m/2,n/2)
interface
  subroutine leaf(m,k,n,a,lda,b,ldb,c,ldc,accumulate)
    import wp
    integer,intent(in)::m,k,n,lda,ldb,ldc
    real(wp),intent(in)::a(lda,*),b(ldb,*)
    real(wp),intent(inout)::c(ldc,*)
    logical,intent(in)::accumulate
  end subroutine
end interface
integer h,d,w,i,j
h=m/2;d=k/2;w=n/2
if(min(h,d,w)==0)then
  call leaf(m,k,n,a,m,b,k,c,m,.false.)
  return
end if
select case(variant)
case(1)
  ! Strassen. Place products 1, 2, 3 directly in C11, C21 and C12.
  do j=1,d
    do i=1,h
      x(i,j)=a(i,j)+a(h+i,d+j)
    end do
  end do
  do j=1,w
    do i=1,d
      y(i,j)=b(i,j)+b(d+i,w+j)
    end do
  end do
  call leaf(h,d,w,x,h,y,d,c,m,.false.)
  do j=1,d
    do i=1,h
      x(i,j)=a(h+i,j)+a(h+i,d+j)
    end do
  end do
  call leaf(h,d,w,x,h,b,k,c(h+1,1),m,.false.)
  do j=1,w
    do i=1,d
      y(i,j)=b(i,w+j)-b(d+i,w+j)
    end do
  end do
  call leaf(h,d,w,a,m,y,d,c(1,w+1),m,.false.)
  do j=1,w
    do i=1,d
      y(i,j)=b(d+i,j)-b(i,j)
    end do
  end do
  call leaf(h,d,w,a(h+1,d+1),m,y,d,p,h,.false.)
  do j=1,w
    do i=1,h
      c(i+h,j+w)=(c(i,j)-c(i+h,j))+c(i,j+w)
      c(i,j)=c(i,j)+p(i,j)
      c(i+h,j)=c(i+h,j)+p(i,j)
    end do
  end do
  do j=1,d
    do i=1,h
      x(i,j)=a(i,j)+a(i,d+j)
    end do
  end do
  call leaf(h,d,w,x,h,b(d+1,w+1),k,p,h,.false.)
  do j=1,w
    do i=1,h
      c(i,j)=c(i,j)-p(i,j)
      c(i,w+j)=c(i,w+j)+p(i,j)
    end do
  end do
  do j=1,d
    do i=1,h
      x(i,j)=a(h+i,j)-a(i,j)
    end do
  end do
  do j=1,w
    do i=1,d
      y(i,j)=b(i,j)+b(i,w+j)
    end do
  end do
  call leaf(h,d,w,x,h,y,d,c(h+1,w+1),m,.true.)
  do j=1,d
    do i=1,h
      x(i,j)=a(i,d+j)-a(h+i,d+j)
    end do
  end do
  do j=1,w
    do i=1,d
      y(i,j)=b(d+i,j)+b(d+i,w+j)
    end do
  end do
  call leaf(h,d,w,x,h,y,d,c,m,.true.)
case(2)
  ! Strassen-Winograd. Seven products and fifteen block additions.
  ! P1 goes in C11 and P5 in C22. Retain S1 and T1 for S2 and T2.
  call leaf(h,d,w,a,m,b,k,c,m,.false.)
  do j=1,d
    do i=1,h
      x(i,j)=a(h+i,j)+a(h+i,d+j)
    end do
  end do
  do j=1,w
    do i=1,d
      y(i,j)=b(i,w+j)-b(i,j)
    end do
  end do
  call leaf(h,d,w,x,h,y,d,c(h+1,w+1),m,.false.)
  do j=1,d
    do i=1,h
      x(i,j)=x(i,j)-a(i,j)
    end do
  end do
  do j=1,w
    do i=1,d
      y(i,j)=b(d+i,w+j)-y(i,j)
    end do
  end do
  call leaf(h,d,w,x,h,y,d,c(1,w+1),m,.false.)
  do j=1,d
    do i=1,h
      x(i,j)=a(i,d+j)-x(i,j)
    end do
  end do
  do j=1,w
    do i=1,d
      y(i,j)=y(i,j)-b(d+i,j)
    end do
  end do
  call leaf(h,d,w,x,h,b(d+1,w+1),k,p,h,.false.)
  call leaf(h,d,w,a(h+1,d+1),m,y,d,c(h+1,1),m,.false.)
  block
    real(wp)u2
    do j=1,w
      do i=1,h
        u2=c(i,j)+c(i,w+j)
        c(i,w+j)=(u2+c(h+i,w+j))+p(i,j)
        p(i,j)=u2
      end do
    end do
  end block
  do j=1,d
    do i=1,h
      x(i,j)=a(i,j)-a(h+i,j)
    end do
  end do
  do j=1,w
    do i=1,d
      y(i,j)=b(d+i,w+j)-b(i,w+j)
    end do
  end do
  call leaf(h,d,w,x,h,y,d,p,h,.true.)
  call leaf(h,d,w,a(1,d+1),m,b(d+1,1),k,c,m,.true.)
  do j=1,w
    do i=1,h
      c(h+i,j)=p(i,j)-c(h+i,j)
      c(h+i,w+j)=p(i,j)+c(h+i,w+j)
    end do
  end do
case default
  error stop "invalid seven-product variant"
end select
if(2*d<k)call leaf(2*h,1,2*w,a(1,k),m,b(k,1),k,c,m,.true.)
if(2*h<m)call leaf(1,k,2*w,a(m,1),m,b,k,c(m,1),m,.false.)
if(2*w<n)call leaf(m,k,1,a,m,b(1,n),k,c(1,n),m,.false.)
