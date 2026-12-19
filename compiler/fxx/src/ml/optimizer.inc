  subroutine sgd_update(w,g,velocity,rate,b1,decay)
    real(sp),contiguous,intent(inout) :: w(:,:),velocity(:,:)
    real(sp),contiguous,intent(in) :: g(:,:)
    real(sp),intent(in) :: rate,b1,decay
    real(sp) v,value
    integer i,j,largest
    largest=0
    do j=1,size(w,2)
      do i=1,size(w,1)
        v=b1*velocity(i,j)+(g(i,j)+decay*w(i,j))
        value=w(i,j)-rate*v
        largest=max(largest,ibits(transfer(value,0),23,8))
        velocity(i,j)=v
        w(i,j)=value
      end do
    end do
    if(largest==255)call abort_ad('nonfinite update')
  end subroutine

  integer(c_int) function ad_step(kind,rate,b1,b2,eps,decay) bind(c,name='fpp_ad_step')
    integer(c_int),value :: kind
    real(sp),value :: rate,b1,b2,eps,decay
    integer i
    real(sp) alpha,inv,shrink
    if(last_backward==0)call abort_ad('gradients required')
    if(.not.all(finite([rate,b1,b2,eps,decay])))call abort_ad('nonfinite optimizer setting')
    if(kind<1.or.kind>2.or.(opt/=0.and.kind/=opt))call abort_ad('optimizer change requires reset')
    if(rate<=0.or.b1<0.or.b1>=1.or.decay<0)call abort_ad('optimizer setting')
    if(kind==2.and.(b2<0.or.b2>=1.or.eps<=0))call abort_ad('AdamW setting')
    if(updates==huge(updates))call abort_ad('update count')
    opt=kind
    updates=updates+1
    shrink=1.0_sp-rate*decay
    if(.not.finite(shrink).or.shrink<0)call abort_ad('decay too large')
    do i=1,used
      associate(t=>tape(i))
        if(t%op/=parameter_node.or..not.t%has_grad)cycle
        t%iterations=t%iterations+1
        if(kind==1)then
          ! SGD with momentum and classical L2 regularization.
          call sgd_update(t%x,t%g,t%velocity,rate,b1,decay)
        else
          ! Adam with bias correction and decoupled weight decay.
          alpha=rate/(1.0_sp-b1**t%iterations)
          inv=1.0_sp/sqrt(1.0_sp-b2**t%iterations)
          t%velocity=b1*t%velocity+(1.0_sp-b1)*t%g
          t%second=b2*t%second+(1.0_sp-b2)*(t%g*t%g)
          t%x=shrink*t%x-alpha*t%velocity/(sqrt(t%second)*inv+eps)
          if(.not.all(finite(t%second)))call abort_ad('nonfinite second moment')
          if(.not.all(finite(t%x)))call abort_ad('nonfinite update')
        end if
      end associate
    end do
    last_output=0;last_backward=0
    ad_step=0
  end function
