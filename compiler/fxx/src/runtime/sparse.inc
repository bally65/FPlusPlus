! Zero-based CSR with an explicit trailing row pointer. Check every pointer
! and column before narrowing to a machine subscript. Duplicates are summed.
subroutine fpp_spmv(ptr,col,values,x,z,line)
  type(fpp_store),intent(in)::ptr,col
  type(fpp_tensor),intent(in)::values,x
  type(fpp_tensor),intent(inout)::z
  integer,intent(in)::line
  integer i,n,k,j,lo,hi
  real(8) s
  n=ptr%n-1
  if(n<1.or.col%n/=size(values%x8))call fpp_error("CSR dimensions",line)
  if(ptr%iv(1)/=0.or.ptr%iv(n+1)/=col%n)call fpp_error("CSR row endpoints",line)
  call tensor_allocate(z,[int(n,8)],8,line)
  lo=0
  do i=1,n
    if(ptr%iv(i+1)<lo.or.ptr%iv(i+1)>col%n)call fpp_error("CSR row order",line)
    hi=int(ptr%iv(i+1))
    s=0
    do j=lo+1,hi
      if(col%iv(j)<0.or.col%iv(j)>=size(x%x8))call fpp_error("CSR column index",line)
      k=int(col%iv(j))
      s=s+values%x8(j-1)*x%x8(k)
    end do
    z%x8(i-1)=s
    lo=hi
  end do
end subroutine
