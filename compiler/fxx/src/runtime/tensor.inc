integer function tensor_count(d,line)result(n)
  integer(8),intent(in)::d(:)
  integer,intent(in)::line
  integer i
  n=1
  do i=1,size(d)
    if(d(i)<0.or.d(i)>fpp_tensor_max)call fpp_error("invalid tensor dimension",line)
    if(d(i)==0)then
      if(.not.array_preview)call fpp_error("invalid tensor dimension",line)
      cycle
    end if
    ! Even for empty data, bound the remaining stride and reduction products.
    if(n>fpp_tensor_max/d(i))call fpp_error("tensor element limit",line)
    n=n*int(d(i))
  end do
  if(array_preview.and.any(d==0))n=0
end function
subroutine tensor_reshape(t,d,precision,elements,line)
  type(fpp_tensor),intent(inout)::t
  integer(8),intent(in)::d(:)
  integer,intent(in)::precision,elements,line
  integer(8) shape(size(d))
  integer k,rest
  shape=d
  if(array_preview.and.any(d==-1))then
    if(count(d==-1)>1)call fpp_error("only one inferred reshape dimension is allowed",line)
    k=findloc(d,-1_8,dim=1)
    shape(k)=1
    rest=tensor_count(shape,line)
    if(rest==0)call fpp_error("cannot infer a reshape dimension from a zero product",line)
    if(mod(elements,rest)/=0)call fpp_error("reshape changes element count",line)
    shape(k)=elements/rest
  end if
  if(tensor_count(shape,line)/=elements)call fpp_error("reshape changes element count",line)
  call tensor_allocate(t,shape,precision,line)
end subroutine
subroutine tensor_allocate(t,d,precision,line)
  type(fpp_tensor),intent(inout)::t
  integer(8),intent(in)::d(:)
  integer,intent(in)::precision,line
  integer n,rc
  n=tensor_count(d,line)
  if(allocated(t%dims))then
    if(size(t%dims)/=size(d))deallocate(t%dims)
  end if
  if(.not.allocated(t%dims))then
    allocate(t%dims(size(d)),stat=rc)
    if(rc/=0)call fpp_error("tensor descriptor allocation",line)
  end if
  t%dims(:)=int(d)
  if(precision==4)then
    if(allocated(t%x8))deallocate(t%x8)
    if(allocated(t%x4))then
      if(size(t%x4)==n)return
      deallocate(t%x4)
    end if
    allocate(t%x4(0:n-1),stat=rc)
  else
    if(allocated(t%x4))deallocate(t%x4)
    if(allocated(t%x8))then
      if(size(t%x8)==n)return
      deallocate(t%x8)
    end if
    allocate(t%x8(0:n-1),stat=rc)
  end if
  if(rc/=0)call fpp_error("tensor allocation failed",line)
end subroutine
subroutine tensor_copy(a,b,line)
  type(fpp_tensor),intent(in)::a
  type(fpp_tensor),intent(inout)::b
  integer,intent(in)::line
  call tensor_allocate(b,int(a%dims,8),merge(4,8,allocated(a%x4)),line)
  if(allocated(a%x4))then
    b%x4(:)=a%x4(:)
  else
    b%x8(:)=a%x8(:)
  end if
end subroutine
subroutine tensor_layout(left,right,layout,line)
  ! Full dimension arrays and their leading ranges have unit stride.
  integer,contiguous,intent(in)::left(:),right(:)
  integer,intent(in)::line
  type(fpp_layout),intent(out)::layout
  integer n,i,j,k,l,r,a,b,rc
  n=max(size(left),size(right))
  allocate(layout%dims(n),layout%sa(n),layout%sb(n),stat=rc)
  if(rc/=0)call fpp_error("layout allocation failed",line)
  l=1;r=1
  do i=n,1,-1
    j=i-n+size(left);k=i-n+size(right);a=1;b=1
    if(j>0)a=left(j)
    if(k>0)b=right(k)
    if(a/=b.and.a/=1.and.b/=1)call fpp_error("tensor broadcast mismatch",line)
    layout%dims(i)=merge(b,a,a==1)
    layout%sa(i)=merge(l,0,a/=1);layout%sb(i)=merge(r,0,b/=1)
    l=l*a;r=r*b
  end do
end subroutine
subroutine tensor_offsets(layout,block,last,pa,pb)
  type(fpp_layout),intent(in)::layout
  integer,intent(in)::block,last
  integer,intent(out)::pa,pb
  integer j,q,d
  q=block;pa=0;pb=0
  do j=last,1,-1
    d=mod(q,layout%dims(j))
    pa=pa+d*layout%sa(j);pb=pb+d*layout%sb(j)
    q=q/layout%dims(j)
  end do
end subroutine
subroutine tensor_product_setup(x,y,dest,p,layout,m,k,n,line)
  type(fpp_tensor),intent(in)::x,y
  type(fpp_tensor),intent(inout)::dest
  integer,intent(in)::p,line
  type(fpp_layout),intent(out)::layout
  integer,intent(out)::m,k,n
  integer a,b
  integer,allocatable::d(:)
  a=size(x%dims);b=size(y%dims)
  if(min(a,b)==0)call fpp_error("matrix operand has rank zero",line)
  k=x%dims(a);m=1;n=1
  if(k/=y%dims(max(1,b-1)))call fpp_error("matmul inner dimensions differ",line)
  call tensor_layout(x%dims(:max(0,a-2)),y%dims(:max(0,b-2)),layout,line)
  d=layout%dims
  if(a>1)then
    m=x%dims(a-1);d=[d,m]
  end if
  if(b>1)then
    n=y%dims(b);d=[d,n]
  end if
  call tensor_allocate(dest,int(d,8),p,line)
end subroutine
integer function tensor_dim(t,axis,line)result(n)
  type(fpp_tensor),intent(in)::t
  integer(8),intent(in)::axis
  integer,intent(in)::line
  if(axis<0.or.axis>=size(t%dims))call fpp_error("tensor axis out of range",line)
  n=t%dims(int(axis)+1)
end function
integer function tensor_index(t,idx,line)result(offset)
  type(fpp_tensor),intent(in)::t
  integer(8),intent(in)::idx(:)
  integer,intent(in)::line
  integer i
  integer(8) subscript
  if(size(idx)/=size(t%dims))call fpp_error("tensor index rank mismatch",line)
  offset=0
  do i=1,size(idx)
    subscript=idx(i)
    if(array_preview.and.subscript<0)subscript=subscript+t%dims(i)
    if(subscript<0.or.subscript>=t%dims(i))call fpp_error("tensor index out of bounds",line)
    offset=offset*t%dims(i)+int(subscript)
  end do
end function
subroutine tensor_section(src,spec,dest,strides,first,precision,line)
  type(fpp_tensor),intent(in)::src
  type(fpp_tensor),intent(inout)::dest
  ! tensor_emit passes a reshape result and its local stride vector.
  ! Their storage is contiguous even for a reversed user tensor slice.
  integer(8),contiguous,intent(in)::spec(:,:)
  integer,contiguous,intent(out)::strides(:)
  integer,intent(out)::first
  integer,intent(in)::precision,line
  integer i,j,axis,step,extent,stride,flags
  integer(8)lo,hi,inc,d(size(strides))
  stride=product(src%dims);first=0;j=0
  do i=1,size(src%dims)
    axis=src%dims(i);flags=int(spec(1,i))
    if(axis>0)stride=stride/axis
    if(flags==0)then
      lo=spec(2,i)
      if(array_preview.and.lo<0)lo=lo+axis
      if(lo<0.or.lo>=axis)call fpp_error("tensor index out of bounds",line)
    else
      inc=spec(4,i)
      if(inc==0)call fpp_error("zero step in tensor slice",line)
      step=int(max(-int(max(1,axis),8),min(inc,int(max(1,axis),8))))
      lo=merge(0,axis-1,step>0);hi=merge(axis,-1,step>0)
      if(btest(flags,1))then
        lo=spec(2,i)
        if(lo<0)lo=lo+axis
      end if
      if(btest(flags,2))then
        hi=spec(3,i)
        if(hi<0)hi=hi+axis
      end if
      if(array_preview)then
        if(step>0)then
          lo=max(0_8,min(lo,int(axis,8)));hi=max(0_8,min(hi,int(axis,8)))
        else
          lo=max(-1_8,min(lo,int(axis-1,8)));hi=max(-1_8,min(hi,int(axis-1,8)))
        end if
      else
        if(lo<0.or.lo>=axis.or.hi< -1.or.hi>axis)call fpp_error("tensor slice out of bounds",line)
      end if
      if((step>0.and.hi<=lo).or.(step<0.and.hi>=lo))then
        if(.not.array_preview)call fpp_error("empty tensor slice",line)
        extent=0;lo=0
      else
        extent=1+int(abs(hi-lo)-1)/abs(step)
      end if
      j=j+1
      if(j>size(strides))call fpp_error("tensor slice rank mismatch",line)
      strides(j)=stride*step;d(j)=extent
    end if
    first=first+int(lo)*stride
  end do
  if(j/=size(strides))call fpp_error("tensor slice rank mismatch",line)
  call tensor_allocate(dest,d,precision,line)
end subroutine
integer function tensor_pick(position,d,strides,first)result(k)
  integer,intent(in)::position,first
  integer,contiguous,intent(in)::d(:),strides(:)
  integer i,n
  k=first;n=position
  do i=size(d),1,-1
    k=k+mod(n,d(i))*strides(i);n=n/d(i)
  end do
end function

subroutine tensor_swap(a,b)
  ! Only loop snapshots use this. No alias survives publication.
  type(fpp_tensor),intent(inout)::a,b
  type(fpp_tensor)tmp
  call move_alloc(a%dims,tmp%dims)
  call move_alloc(b%dims,a%dims)
  call move_alloc(tmp%dims,b%dims)
  call move_alloc(a%x4,tmp%x4)
  call move_alloc(b%x4,a%x4)
  call move_alloc(tmp%x4,b%x4)
  call move_alloc(a%x8,tmp%x8)
  call move_alloc(b%x8,a%x8)
  call move_alloc(tmp%x8,b%x8)
end subroutine
