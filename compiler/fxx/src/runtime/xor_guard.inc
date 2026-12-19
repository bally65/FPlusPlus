! A conservative exactness certificate for binary64 dyadic data.
! Each nonzero input is a multiple of 2**lo with magnitude < 2**hi.
! Reject nonfinite values, negative zero and subnormals before arithmetic.
subroutine fpp_grid(x,lo,hi,ok)
  real(8),intent(in)::x(:)
  integer,intent(out)::lo,hi
  logical,intent(out)::ok
  integer j,e
  integer(8) bits
  ok=.false.;lo=2048;hi=-2048
  do j=1,size(x)
    bits=transfer(x(j),bits)
    if(bits==0)cycle
    e=int(ibits(bits,52,11))-1023
    if(e< -1022.or.e>=1024)return
    lo=min(lo,e-52+trailz(ibset(bits,52)))
    hi=max(hi,e+1)
    if(hi-lo>53)return
  end do
  if(lo==2048)then
    lo=0
    hi=0
  end if
  ok=.true.
end subroutine

logical function fpp_xor_cert(a,b,m,n,cols)result(ok)
  integer,intent(in)::m,n,cols
  real(8),intent(in)::a(0:m*n-1),b(0:n*cols-1)
  integer i,j,la,ha,lb,hb,d
  logical valid
  ok=.false.
  if(n/=m.or.iand(n,n-1)/=0)return
  d=trailz(n)
  call fpp_grid(a(:n-1),la,ha,valid)
  if(.not.valid)return
  ! The two forward transforms and the unnormalized inverse cost at most
  ! 3*d bits beyond the sum of the common-grid widths of the operands.
  if(ha-la+3*d>53.or.ha+d>1023)return
  do i=1,n-1
    do j=0,n-1
      if(transfer(a(n*i+j),0_8)/=transfer(a(ieor(i,j)),0_8))return
    end do
  end do
  call fpp_grid(b,lb,hb,valid)
  if(.not.valid)return
  if(hb+d>1023.or.ha+hb+3*d>1023.or.la+lb< -1022)return
  ok=ha-la+hb-lb+3*d<=53
end function

subroutine fpp_xor_or_ordered(a,b,z,m,n,cols)
  integer,intent(in)::m,n,cols
  real(8),intent(in)::a(0:m*n-1),b(0:n*cols-1)
  real(8),intent(out)::z(0:m*cols-1)
  if(fpp_xor_cert(a,b,m,n,cols))then
    call fpp_xor_kernel(a(0:n-1),b,z,n,cols)
  else
    call fpp_leaf8(cols,n,m,b,cols,a,n,z,cols,.false.)
  end if
end subroutine
