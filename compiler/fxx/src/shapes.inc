  ! Shapes use logical, row-major axes. Three slots remain available to old
  ! vector/matrix paths, even for scalars. Higher ranks grow with the input.
  pure function padded(d)result(a)
    integer,intent(in)::d(:)
    integer,allocatable::a(:)
    allocate(a(max(3,size(d))));a=0;a(:size(d))=d
  end function
  pure logical function same_shape(x,y)
    integer,intent(in)::x(:),y(:)
    same_shape=.false.
    if(size(x)==size(y))same_shape=all(x==y)
  end function
  function common_axes(x,y)result(d)
    integer,intent(in)::x(:),y(:)
    integer,allocatable::d(:)
    integer i,j,k,n,a,b
    n=max(size(x),size(y));allocate(d(n))
    do i=1,n
      j=i+size(x)-n;k=i+size(y)-n;a=1;b=1
      if(j>0)a=x(j)
      if(k>0)b=y(k)
      if(a/=b.and.a/=1.and.b/=1)call fail('array shapes differ on broadcast axis '//str(i-1))
      d(i)=max(a,b)
    end do
  end function
  subroutine broadcast_pair(lhs,rhs,a,b,d)
    integer,intent(in)::lhs,rhs
    integer,intent(out)::a,b
    integer,allocatable,intent(out)::d(:)
    integer ra,rb
    a=lhs;b=rhs;ra=count(v(a)%d>0);rb=count(v(b)%d>0)
    if(ra==0)then
      d=v(b)%d
    else if(rb==0.or.same_shape(v(a)%d,v(b)%d))then
      d=v(a)%d
    else
      d=padded(common_axes(v(a)%d(:ra),v(b)%d(:rb)))
      if(.not.same_shape(d,v(a)%d))a=add(node(op='broadcast',a=lhs,d=d,prec=v(lhs)%prec,ty=v(lhs)%ty))
      if(.not.same_shape(d,v(b)%d))b=add(node(op='broadcast',a=rhs,d=d,prec=v(rhs)%prec,ty=v(rhs)%ty))
    end if
  end subroutine
  integer function mat_node(a,b)result(k)
    integer,intent(in)::a,b
    integer,allocatable::batch(:),dims(:)
    integer ra,rb,p
    if(is_dynamic(a).or.is_dynamic(b))then
      k=runtime_binary('matmul',a,b);return
    end if
    ra=count(v(a)%d>0);rb=count(v(b)%d>0)
    if(v(a)%ty/=0.or.v(b)%ty/=0)call fail('matmul requires real operands')
    if(min(ra,rb)<1)call fail('expected matrix or vector operands')
    if(v(a)%d(ra)/=v(b)%d(max(1,rb-1)))call fail('matmul inner dimensions differ')
    p=max(4,v(a)%prec,v(b)%prec)
    if(ra==1.and.rb==1)then
      k=add(node(op='dot',a=a,b=b,prec=p));return
    end if
    batch=common_axes(v(a)%d(:max(0,ra-2)),v(b)%d(:max(0,rb-2)))
    dims=batch
    if(ra>1)dims=[dims,v(a)%d(ra-1)]
    if(rb>1)dims=[dims,v(b)%d(rb)]
    k=add(node(op='matmul',a=a,b=b,d=padded(dims),prec=p))
  end function
