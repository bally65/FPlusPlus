subroutine fpp_band(strip,x,out,line)
  type(fpp_tensor),intent(in)::strip,x
  type(fpp_tensor),intent(inout)::out
  integer,intent(in)::line
  integer n
  n=size(x%x8)
  if(strip%dims(1)/=3.or.(strip%dims(2)/=1.and.strip%dims(2)/=n)) &
    call fpp_error("expected three rows of one or n band coefficients",line)
  call tensor_allocate(out,[int(n,8)],8,line)
  call apply_strip(n,strip%x8,strip%dims(2)==1,x%x8,out%x8)
end subroutine
