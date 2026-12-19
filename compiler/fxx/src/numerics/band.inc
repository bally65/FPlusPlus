  ! A three-row strip contains the subdiagonal, diagonal and
  ! superdiagonal by output row. Three scalars denote constant bands.
  logical function band_shape(n,nb,nout)result(valid)
    integer(c_size_t),intent(in)::n,nb,nout
    valid=.false.
    if(n<1.or.n>huge(1)/3.or.nout/=n)return
    valid=nb==3.or.nb==3*n
  end function

  include 'band_kernel.inc'

  integer(c_int) function spmv(band,nb,x,n,y,nout) bind(c,name="fpp_band64") result(rc)
    integer(c_size_t),value::n,nb,nout
    real(dp),intent(in)::band(*),x(*)
    real(dp),intent(out)::y(*)
    rc=invalid_shape
    if(.not.band_shape(n,nb,nout))return
    call apply_strip(int(n),band,nb==3,x,y)
    rc=0
  end function

  ! Solve after an LDL^T factorization. Rows of the factor store reciprocal
  ! pivots and the subdiagonal of the unit lower triangular matrix.
  integer(c_int) function ldlt(fac,nf,b,n,x,nout) bind(c,name="fpp_ldlt64") result(rc)
    integer(c_size_t),value::n,nf,nout
    real(dp),intent(in)::fac(*),b(*)
    real(dp),intent(out)::x(*)
    integer j,m,bad
    integer(8),parameter::inf=shiftl(2047_8,52)
    integer(8) d,l
    rc=invalid_shape
    if(n<1.or.n>huge(1)/2.or.nout/=n)return
    if(nf/=2*n)return
    m=int(n)
    rc=bad_pivot
    ! Test the full factor, including the unused first subdiagonal slot.
    ! Nonpositive pivots include both signed zeros. Negative multipliers
    ! are allowed and the exponent detects NaNs and infinities.
    bad=0
    do j=1,m
      d=transfer(fac(j),0_8)
      l=iand(transfer(fac(m+j),0_8),huge(0_8))
      bad=ior(bad,merge(1,0,d<=0.or.d>=inf.or.l>=inf))
    end do
    if(bad/=0)return
    x(1)=b(1)
    do j=2,m
      x(j)=b(j)-fac(m+j)*x(j-1)
    end do
    x(m)=x(m)*fac(m)
    do j=m-1,1,-1
      x(j)=x(j)*fac(j)-fac(m+j+1)*x(j+1)
    end do
    rc=invalid_input
    bad=0
    do j=1,m
      d=iand(transfer(x(j),0_8),huge(0_8))
      bad=ior(bad,merge(1,0,d>=inf))
    end do
    if(bad/=0)return
    rc=0
  end function

  real(dp) function dot_ordered(n,x,y)result(s)
    integer,intent(in)::n
    real(dp),intent(in)::x(n),y(n)
    integer j
    s=0.0_dp
    do j=1,n
      s=s+x(j)*y(j)
    end do
  end function

  ! A true residual is always checked before reporting success. A failed
  ! residual test restarts the recurrence from the explicitly formed error.
  integer(c_int) function cg(band,nb,b,n,rtol,steps,x,nout) bind(c,name="fpp_band_cg64") result(rc)
    integer(c_size_t),value::n,nb,nout
    integer(c_int64_t),value::steps
    real(dp),value::rtol
    real(dp),intent(in)::band(*),b(*)
    real(dp),intent(out)::x(*)
    real(dp),allocatable::p(:),r(:),y(:)
    real(dp) rr,rr2,alpha,beta,curvature,tolerance
    integer m,j,stat
    integer(c_int64_t) k
    rc=invalid_shape
    if(.not.band_shape(n,nb,nout))return
    rc=invalid_input
    if(steps<0.or.steps==huge(steps).or..not.ieee_is_finite(rtol).or.rtol<=0.0_dp)return
    m=int(n)
    if(.not.all(ieee_is_finite(band(1:nb))))return
    rr=dot_ordered(m,b,b)
    if(.not.ieee_is_finite(rr))return
    x(:m)=0.0_dp
    if(rr==0.0_dp)then
      if(all(b(1:m)==0.0_dp))rc=0
      return
    end if
    tolerance=rtol*sqrt(rr)
    if(.not.ieee_is_finite(tolerance))return
    allocate(p(m),r(m),y(m),stat=stat)
    rc=no_memory
    if(stat/=0)return
    p=b(:m)
    r=p
    do k=1,steps
      call apply_strip(m,band,nb==3,p,y)
      curvature=dot_ordered(m,p,y)
      rc=bad_pivot
      if(curvature<=0.0_dp.or..not.ieee_is_finite(curvature))return
      alpha=rr/curvature
      do concurrent(j=1:m)
        x(j)=x(j)+alpha*p(j)
        r(j)=r(j)-alpha*y(j)
      end do
      rr2=dot_ordered(m,r,r)
      rc=invalid_input
      if(.not.ieee_is_finite(rr2))return
      if(sqrt(rr2)<=tolerance)then
        call apply_strip(m,band,nb==3,x,y)
        r=b(:m)-y
        rr=dot_ordered(m,r,r)
        if(.not.ieee_is_finite(rr))return
        if(sqrt(rr)<=tolerance)then
          rc=0
          return
        end if
        p=r
        cycle
      end if
      beta=rr2/rr
      p=r+beta*p
      rr=rr2
    end do
    rc=no_convergence
  end function
