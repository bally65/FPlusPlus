! Natural-order Walsh-Hadamard transform on the leading, power-of-two axis.
! The forward and inverse share one kernel. Two applications multiply by n.
subroutine fpp_walsh64(a,z,line)
  type(fpp_tensor),intent(in)::a
  type(fpp_tensor),intent(inout)::z
  integer,intent(in)::line
  integer n
  n=a%dims(1)
  if(iand(n,n-1)/=0)call fpp_error("Walsh length must be a power of two",line)
  call tensor_copy(a,z,line)
  call fpp_walsh_rows(z%x8,n,size(z%x8)/n)
end subroutine
! For A(i,j) = first(ieor(i,j)), the columns of B may be arbitrary.
! Work on panels to limit traffic beyond the cache. Return every entry.
subroutine fpp_xor_mm(first,b,z,line)
  type(fpp_tensor),intent(in)::first,b
  type(fpp_tensor),intent(inout)::z
  integer,intent(in)::line
  integer n,cols
  n=first%dims(1)
  if(iand(n,n-1)/=0)call fpp_error("Walsh length must be a power of two",line)
  if(b%dims(1)/=n)call fpp_error("XOR product inner dimensions differ",line)
  cols=size(b%x8)/n
  call tensor_allocate(z,int(b%dims,8),8,line)
  call fpp_xor_kernel(first%x8,b%x8,z%x8,n,cols)
end subroutine
