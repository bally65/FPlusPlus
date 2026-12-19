  integer(c_int) function product(a,na,b,nb,k,c,nc) bind(c,name="fpp_apple_mm64")result(rc)
    integer(c_size_t),value::na,nb,nc
    integer(c_int64_t),value::k
    real(dp),intent(in)::a(*),b(*)
    real(dp),intent(inout)::c(*)
    integer h,w
    rc=invalid_shape
    if(na<1.or.na/=nc.or.na>huge(1).or.k<1.or.k>huge(1))return
    if(nb/=k*k.or.mod(na,k)/=0.or.nb>huge(1))return
    h=int(na/k)
    w=int(k)
    ! CblasRowMajor, CblasNoTrans. The square right operand preserves size.
    call gemm(101,111,111,h,w,w,1.0_dp,a,w,b,w,0.0_dp,c,w)
    rc=0
  end function

  integer(c_int) function lapack(a,na,b,n,x,nout) bind(c,name="fpp_apple_lu64")result(rc)
    integer(c_size_t),value::na,n,nout
    real(dp),intent(in)::a(*),b(*)
    real(dp),intent(out)::x(*)
    real(dp),allocatable::m(:,:)
    integer(c_int),allocatable::piv(:)
    integer j,h,stat
    real(dp) bound
    rc=invalid_shape
    if(n<1.or.n>huge(1).or.nout/=n)return
    if(na/=n*n.or.na>huge(1))return
    h=int(n)
    rc=invalid_input
    if(.not.all(ieee_is_finite(b(1:h))).or..not.all(ieee_is_finite(a(1:na))))return
    bound=real(h,dp)*epsilon(1.0_dp)*maxval(abs(a(1:na)))
    allocate(m(h,h),piv(h),stat=stat)
    rc=no_memory
    if(stat/=0)return
    do j=1,h
      m(j,:)=a((j-1)*h+1:j*h)
    end do
    x(:h)=b(:h)
    rc=bad_pivot
    if(gesv(h,m,piv,x)/=0)return
    do j=1,h
      if(abs(m(j,j))<=bound.or..not.ieee_is_finite(m(j,j)))return
    end do
    if(.not.all(ieee_is_finite(x(:h))))return
    rc=0
  end function

  integer(c_int) function tridiag(a,na,b,n,x,nout)bind(c,name="fpp_apple_pt64")result(rc)
    integer(c_size_t),value::na,n,nout
    real(dp),intent(in)::a(*),b(*)
    real(dp),intent(out)::x(*)
    real(dp),allocatable::d(:),e(:)
    integer h,stat
    rc=invalid_shape
    if(n<1.or.n>huge(1)/3.or.nout/=n)return
    if(na/=3.and.na/=3*n)return
    h=int(n)
    rc=invalid_input
    if(.not.all(ieee_is_finite(b(1:h))).or..not.all(ieee_is_finite(a(1:na))))return
    allocate(d(h),e(max(1,h-1)),stat=stat)
    if(stat/=0)then
      rc=no_memory
      return
    end if
    if(na==3)then
      if(h>1.and.a(1)/=a(3))return
      d=a(2)
      e=a(1)
    else
      if(any(a(2:h)/=a(2*h+1:3*h-1)))return
      d=a(h+1:2*h)
      e=a(2:h)
    end if
    x(1:h)=b(1:h)
    rc=bad_pivot
    if(ptsv(h,d,e,x)/=0)return
    if(.not.all(ieee_is_finite(x(:h))))return
    rc=0
  end function
