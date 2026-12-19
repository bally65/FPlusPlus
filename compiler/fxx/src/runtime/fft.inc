! Radix-2 complex transform. Every array has a trailing real, imaginary pair.
! Powers of two make the twiddle indexing exact. The caller supplies the table.
subroutine fpp_fft2(z,roots,result,line)
  type(fpp_tensor),intent(in)::z,roots
  type(fpp_tensor),intent(inout)::result
  integer,intent(in)::line
  integer n
  n=z%dims(1)
  if(iand(n,n-1)/=0)call fpp_error("radix-2 length must be a power of two",line)
  if(z%dims(2)/=2.or.roots%dims(2)/=2.or.roots%dims(1)/=max(n/2,1)) &
    call fpp_error("radix-2 table or input shape",line)
  call tensor_allocate(result,int(z%dims,8),8,line)
  call fpp_fft2_kernel(n,z%x8,roots%x8,result%x8)
end subroutine
subroutine fpp_fft2_kernel(n,a,w,x)
  integer,intent(in)::n
  real(8),intent(in)::a(2,0:n-1),w(2,0:max(n/2,1)-1)
  real(8),intent(out)::x(2,0:n-1)
  real(8) r,s,u,v,wr,wi
  integer i,j,m,p,q,k,h,stride
  j=0
  do i=0,n-1
    x(:,j)=a(:,i)
    m=shiftr(n,1)
    do while(iand(j,m)/=0)
      j=ieor(j,m)
      m=shiftr(m,1)
    end do
    j=ior(j,m)
  end do
  h=1
  do while(h<n)
    stride=n/(2*h)
    do i=0,n-1,2*h
      do j=0,h-1
        k=j*stride
        p=i+j
        q=p+h
        wr=w(1,k);wi=w(2,k)
        r=x(1,p);s=x(2,p)
        u=wr*x(1,q)-wi*x(2,q)
        v=wi*x(1,q)+wr*x(2,q)
        x(1,p)=r+u;x(2,p)=s+v
        x(1,q)=r-u;x(2,q)=s-v
      end do
    end do
    h=h*2
  end do
end subroutine
