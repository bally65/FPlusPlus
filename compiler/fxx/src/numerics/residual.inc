  ! Form A*x-b from the original bands after the solve. One private block
  ! holds the differences. Compute the scale once and preserve the exact
  ! reduction order used by the F++ norm() operator.
  real(c_double) function residual(band,nb,x,n,rhs,nrhs) bind(c,name="fpp_band_residual64")result(value)
    integer(c_size_t),value::nb,n,nrhs
    real(dp),intent(in)::band(*),x(*),rhs(*)
    real(dp),allocatable::large(:)
    real(dp) local(512)
    integer stat
    value=-1.0_dp
    if(.not.band_shape(n,nb,nrhs))return
    if(n<=size(local))then
      value=strip_residual(int(n),band,nb==3,x,rhs,local)
    else
      allocate(large(n),stat=stat)
      if(stat/=0)return
      value=strip_residual(int(n),band,nb==3,x,rhs,large)
    end if
  end function

  real(dp) function strip_residual(n,band,uniform,x,rhs,work)result(value)
    integer,intent(in)::n
    logical,intent(in)::uniform
    real(dp),intent(in)::band(*),x(n),rhs(n)
    real(dp),intent(out)::work(n)
    real(dp) mag,inv,ss,y
    integer(8),parameter::inf=shiftl(2047_8,52)
    integer(8) high
    integer j
    call apply_strip(n,band,uniform,x,work)
    high=0
    do j=1,n
      work(j)=work(j)-rhs(j)
      high=max(high,iand(transfer(work(j),0_8),huge(0_8)))
    end do
    value=-1.0_dp
    if(high>=inf)return
    value=0.0_dp
    if(high==0)return
    mag=scale(0.5_dp,exponent(transfer(high,0.0_dp)))
    ss=0.0_dp
    if(mag>=tiny(1.0_dp).and.mag<=1.0_dp/tiny(1.0_dp))then
      ! A normal power of two with a normal reciprocal scales exactly
      ! like division, including the rounding of a subnormal result.
      inv=1.0_dp/mag
      do j=1,n
        y=work(j)*inv
        ss=ss+y*y
      end do
    else
      do j=1,n
        y=work(j)/mag
        ss=ss+y*y
      end do
    end if
    value=mag*sqrt(ss)
    if(.not.ieee_is_finite(value))value=-1.0_dp
  end function
