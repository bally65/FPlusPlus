  ! Unit string with fixed endpoints. Integrate every interior node. The
  ! fourth column is the relative energy error of the discrete system.
  integer(c_int) function verlet(seed,n,shape,nt,dt,omega,history,nout) bind(c,name="fpp_verlet64") result(rc)
    integer(c_size_t),value::n,nt,nout
    real(dp),intent(in)::seed(*),shape(*)
    real(dp),value::dt,omega
    real(dp),intent(out)::history(*)
    real(dp),allocatable::u(:,:),v(:),a(:)
    real(dp) dx,half,e0,t,scale,kinetic,potential
    integer m,i,j,mid,steps,stat,cur,next
    rc=invalid_shape
    if(n<3.or.n>huge(1)-2.or.nt/=nout.or.nt<4.or.nt>huge(1).or.mod(nt,4_c_size_t)/=0)return
    m=int(n)
    mid=m/2+1
    steps=int(nt/4)
    dx=1.0_dp/(m+1)
    rc=invalid_input
    if(.not.ieee_is_finite(dt).or..not.ieee_is_finite(omega).or.dt<=0.0_dp.or.dt>=dx)return
    if(.not.all(ieee_is_finite(seed(:m))))return
    scale=dx*dx
    allocate(u(0:m+1,2),v(m),a(m),stat=stat)
    rc=no_memory
    if(stat/=0)return
    u(0,:)=0.0_dp
    u(m+1,:)=0.0_dp
    u(1:m,1)=seed(:m)
    do concurrent(i=1:m)
      a(i)=(u(i-1,1)-2.0_dp*u(i,1)+u(i+1,1))/scale
    end do
    half=0.5_dp*dt
    e0=-0.5_dp*dx*dot_ordered(m,u(1:m,1),a)
    rc=invalid_input
    if(e0<=0.0_dp.or..not.ieee_is_finite(e0))return
    ! v holds the preceding half-step velocity. At t=0 the first
    ! half-kick cancels exactly. Later steps perform the same two
    ! half-kicks as the unfused velocity Verlet scheme, without storing
    ! and reloading a full acceleration vector at every step.
    v=-half*a
    cur=1
    do j=0,steps-1
      t=real(j,dp)*dt
      next=3-cur
      history(4*j+1)=t
      history(4*j+2)=u(mid,cur)
      history(4*j+3)=seed(mid)*cos(omega*t)
      if(m==31)then
        call advance_string(31,u(:,cur),u(:,next),v,dt,1.0_dp/1024,kinetic,potential)
      else
        call advance_string(m,u(:,cur),u(:,next),v,dt,scale,kinetic,potential)
      end if
      history(4*j+4)=0.5_dp*dx*(kinetic-potential)/e0-1.0_dp
      cur=next
    end do
    if(.not.all(ieee_is_finite(history(1:nout))))return
    rc=0
  end function

  subroutine advance_string(m,u,next,v,dt,scale,kinetic,potential)
    integer,intent(in)::m
    real(dp),intent(in)::u(0:m+1),dt,scale
    real(dp),intent(inout)::next(0:m+1),v(m)
    real(dp),intent(out)::kinetic,potential
    real(dp) velocity,acceleration,kick
    real(dp) speed(4),work(4)
    integer i,j,bulk
    bulk=m-mod(m,4)
    speed=0.0_dp
    work=0.0_dp
    do j=1,bulk,4
      do i=j,j+3
        acceleration=(u(i-1)-2.0_dp*u(i)+u(i+1))/scale
        kick=(0.5_dp*dt)*acceleration
        velocity=v(i)+kick
        speed(i-j+1)=speed(i-j+1)+velocity*velocity
        work(i-j+1)=work(i-j+1)+u(i)*acceleration
        v(i)=velocity+kick
        next(i)=u(i)+dt*v(i)
      end do
    end do
    kinetic=sum(speed)
    potential=sum(work)
    do i=bulk+1,m
      acceleration=(u(i-1)-2.0_dp*u(i)+u(i+1))/scale
      kick=(0.5_dp*dt)*acceleration
      velocity=v(i)+kick
      kinetic=kinetic+velocity*velocity
      potential=potential+u(i)*acceleration
      v(i)=velocity+kick
      next(i)=u(i)+dt*v(i)
    end do
  end subroutine
