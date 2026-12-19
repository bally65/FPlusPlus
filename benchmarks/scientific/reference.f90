! Independent array-based Fortran references. Shapes are fixed by the harness.
module numerical_baseline
  use iso_c_binding
  implicit none
  integer,parameter::dp=c_double
contains
  subroutine csr(n,rows,cols,values,x,y) bind(c,name="reference_csr")
    integer(c_int),value::n
    integer(c_long),intent(in)::rows(0:n)
    integer(c_int),intent(in)::cols(0:*)
    real(dp),intent(in)::values(0:*),x(0:n-1)
    real(dp),intent(out)::y(0:n-1)
    integer i,j
    real(dp) s
    do i=0,n-1
      s=0.0_dp
      do j=int(rows(i)),int(rows(i+1))-1
        s=s+values(j)*x(cols(j))
      end do
      y(i)=s
    end do
  end subroutine

  subroutine implicit_wave_operator(n,x,y)bind(c,name="reference_stencil")
    integer(c_int),value::n
    real(dp),intent(in)::x(n)
    real(dp),intent(out)::y(n)
    integer i
    y(1)=2.0_dp*x(1)-x(2)
    y(n)=2.0_dp*x(n)-x(n-1)
    do i=2,n-1
      y(i)=2.0_dp*x(i)-x(i-1)-x(i+1)
    end do
  end subroutine

  integer(c_int) function cg(n,rows,cols,values,b,x,stencil)bind(c,name="reference_cg")result(steps)
    integer(c_int),value::n,stencil
    integer(c_long),intent(in)::rows(0:n)
    integer(c_int),intent(in)::cols(0:*)
    real(dp),intent(in)::values(0:*),b(n)
    real(dp),intent(out)::x(n)
    real(dp) residual(n),p(n),ax(n),rho,next,alpha,tol
    integer k
    x=0
    residual=b
    p=residual
    rho=dot_product(b,b)
    tol=sqrt(rho)*1.e-10_dp
    steps=-1
    do k=1,3*n
      if(stencil/=0)then
        call implicit_wave_operator(n,p,ax)
      else
        call csr(n,rows,cols,values,p,ax)
      end if
      alpha=rho/dot_product(p,ax)
      residual=residual-alpha*ax
      x=x+alpha*p
      next=dot_product(residual,residual)
      if(sqrt(next)<=tol)then
        if(stencil/=0)then
          call implicit_wave_operator(n,x,ax)
        else
          call csr(n,rows,cols,values,x,ax)
        end if
        residual=b-ax
        rho=dot_product(residual,residual)
        if(sqrt(rho)<=tol)then
          steps=k
          return
        end if
        p=residual
      else
        p=residual+(next/rho)*p
        rho=next
      end if
    end do
  end function

  ! LAPACK DPTTRF stores the diagonal itself, not its reciprocal.
  subroutine ldlt(n,d,e,rhs,y)bind(c,name="reference_spd")
    integer(c_int),value::n
    real(dp),intent(in)::d(n),e(n-1),rhs(n)
    real(dp),intent(out)::y(n)
    integer j
    y(1)=rhs(1)
    do j=2,n
      y(j)=rhs(j)-e(j-1)*y(j-1)
    end do
    y(n)=y(n)/d(n)
    do j=n-1,1,-1
      y(j)=y(j)/d(j)-e(j)*y(j+1)
    end do
  end subroutine

  subroutine solve(n,a,rhs,y) bind(c,name="reference_dense")
    integer(c_int),value::n
    real(dp),intent(in)::a(n,n),rhs(n)
    real(dp),intent(out)::y(n)
    real(dp) u(n,n),tmp,amount,limit
    integer i,j,k,p
    u=a
    y=rhs
    limit=n*epsilon(1.0_dp)*maxval(abs(u))
    do k=1,n
      p=k-1+maxloc(abs(u(k,k:)),dim=1)
      if(abs(u(k,p))<=limit)error stop "bad pivot"
      if(p/=k)then
        do j=k,n
          tmp=u(j,k)
          u(j,k)=u(j,p)
          u(j,p)=tmp
        end do
        tmp=y(p)
        y(p)=y(k)
        y(k)=tmp
      end if
      do i=k+1,n
        amount=u(k,i)/u(k,k)
        u(k+1:,i)=u(k+1:,i)-amount*u(k+1:,k)
        y(i)=y(i)-amount*y(k)
      end do
    end do
    do i=n,1,-1
      y(i)=(y(i)-dot_product(u(i+1:,i),y(i+1:)))/u(i,i)
    end do
  end subroutine

  subroutine series(n,steps,dt,result)bind(c,name="reference_wave")
    integer(c_int),value::n,steps
    real(dp),value::dt
    real(dp),intent(out)::result(4,steps)
    real(dp),parameter::pi=acos(-1.0_dp)
    real(dp) u(0:n+1),v(n),a(n),dx,t,start,omega,e0
    integer i,j,mid
    dx=1.0_dp/(n+1)
    mid=n/2+1
    u(0)=0
    u(n+1)=0
    do i=1,n
      u(i)=sin(pi*dx*i)
    end do
    start=u(mid)
    v=0
    a=(u(0:n-1)-2*u(1:n)+u(2:n+1))/(dx*dx)
    omega=2*sin(pi*dx/2)/dx
    e0=-0.5_dp*dx*dot_product(u(1:n),a)
    do j=1,steps
      t=dt*(j-1)
      result(1,j)=t
      result(2,j)=u(mid)
      result(3,j)=start*cos(omega*t)
      result(4,j)=0.5_dp*dx*(dot_product(v,v)-dot_product(u(1:n),a))/e0-1
      v=v+0.5_dp*dt*a
      u(1:n)=u(1:n)+dt*v
      a=(u(0:n-1)-2*u(1:n)+u(2:n+1))/(dx*dx)
      v=v+0.5_dp*dt*a
    end do
  end subroutine
end module
