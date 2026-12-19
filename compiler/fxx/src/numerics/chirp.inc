  integer(c_int) function blue(z,n,phase,nc,kernel,nk,inv,y,ny)bind(c,name="fpp_chirp64")result(rc)
    integer(c_size_t),value::n,nc,nk,ny
    real(dp),intent(in)::z(0:*),phase(0:*),kernel(0:*)
    integer(c_int),value::inv
    real(dp),intent(out)::y(0:*)
    integer m,p,l
    type(split_pair) workspace
    rc=invalid_shape
    if(n/=ny.or.n/=nc.or.n<2.or.n>2**max_exp.or.mod(n,2_c_size_t)/=0)return
    if(nk<2*n-2.or.nk>2**(max_exp+1).or.mod(nk,2_c_size_t)/=0)return
    if(inv/=0.and.inv/=1)return
    m=int(nk/2)
    p=int(n/2)
    call lock()
    call prepare(m,l,workspace,rc)
    if(rc==0)then
      call convolution(p,m,l,plans(l)%setup,workspace,plans(l)%data,z,phase,kernel,inv,y)
    end if
    call unlock()
  end function

  ! Bluestein with split storage between both FFTs. No per-execution
  ! allocation of a padded input, a temporary spectrum or a convolution.
  subroutine convolution(n,m,l,handle,workspace,data,z,c,w,inverse,y)
    integer,intent(in)::n,m,l,inverse
    type(c_ptr),intent(in)::handle
    type(split_pair),intent(in)::workspace
    real(dp),intent(in)::z(2,0:n-1),c(2,0:n-1),w(2,0:m-1)
    real(dp),intent(inout)::data(0:2*m-1)
    real(dp),intent(out)::y(2,0:n-1)
    integer j
    real(dp) a,b,scale
    do concurrent(j=0:n-1)
      data(j)=z(1,j)*c(1,j)-z(2,j)*c(2,j)
      data(j+m)=z(1,j)*c(2,j)+z(2,j)*c(1,j)
    end do
    data(n:m-1)=0.0_dp
    data(n+m:2*m-1)=0.0_dp
    call fft(handle,workspace,1_c_intptr_t,int(l,c_size_t),1_c_int)
    do j=0,m-1
      a=data(j)
      b=data(j+m)
      data(j)=a*w(1,j)-b*w(2,j)
      data(j+m)=a*w(2,j)+b*w(1,j)
    end do
    call fft(handle,workspace,1_c_intptr_t,int(l,c_size_t),-1_c_int)
    scale=1.0_dp/m
    if(inverse==1)scale=scale/n
    do concurrent(j=0:n-1)
      y(1,j)=(c(1,j)*data(j)-c(2,j)*data(j+m))*scale
      y(2,j)=(c(1,j)*data(j+m)+c(2,j)*data(j))*scale
    end do
  end subroutine
