  elemental real(sp) function sigmoid(x)
    real(sp),intent(in)::x
    real(sp) t
    t=exp(-abs(x))
    sigmoid=merge(1.0_sp,t,x>=0)/(1.0_sp+t)
  end function

  integer function label(x,m)
    real(sp),intent(in)::x
    integer,intent(in)::m
    if(.not.finite(x))call abort_ad('nonfinite class')
    if(x<0.or.x>=m)call abort_ad('class out of range')
    label=int(x)+1
    if(real(label-1,sp)<x)call abort_ad('fractional class')
  end function

  real(c_float) function ad_eval(head) bind(c,name='fpp_ad_eval')
    integer(i64),value :: head
    integer i,a,b,h,j,k
    real(sp) peak,total
    real(c_double) loss
    h=index_of(head)
    tape(:used)%active=.false.
    tape(:used)%has_grad=.false.
    tape(h)%active=.true.
    do i=h,1,-1
      if(.not.tape(i)%active)cycle
      a=tape(i)%a;b=tape(i)%b
      if(a>0)tape(a)%active=.true.
      if(b>0)tape(b)%active=.true.
    end do
    do i=1,h
      if(.not.tape(i)%active)cycle
      associate(t=>tape(i))
        a=t%a;b=t%b
        select case(t%op)
        case(input,parameter_node)
          if(.not.t%initialized)call abort_ad('unbound input')
        case(mm)
          call product(tape(b)%x,tape(a)%x,t%x,.false.,.false.,.false.)
        case(plus)
          if(tape(b)%n==1)then
            do j=1,t%n
              t%x(:,j)=tape(a)%x(:,j)+tape(b)%x(:,1)
            end do
          else
            t%x=tape(a)%x+tape(b)%x
          end if
        case(relu)
          t%x=max(0.0_sp,tape(a)%x)
        case(hadamard)
          t%x=tape(a)%x*tape(b)%x
        case(hyperbolic)
          t%x=tanh(tape(a)%x)
        case(sig)
          t%x=sigmoid(tape(a)%x)
        case(swish)
          t%aux=sigmoid(tape(a)%x)
          t%x=tape(a)%x*t%aux
        case(transposed)
          t%x=transpose(tape(a)%x)
        case(mse)
          t%x(1,1)=sum((tape(a)%x-tape(b)%x)**2)/real(size(tape(a)%x),sp)
        case(ce)
          loss=0
          do j=1,tape(a)%n
            k=label(tape(b)%x(1,j),tape(a)%m)
            peak=maxval(tape(a)%x(:,j))
            t%aux(:,j)=exp(tape(a)%x(:,j)-peak)
            total=sum(t%aux(:,j))
            t%aux(:,j)=t%aux(:,j)/total
            loss=loss+real(peak-tape(a)%x(k,j)+log(total),c_double)
            t%aux(k,j)=t%aux(k,j)-1
          end do
          t%x(1,1)=real(loss/tape(a)%n,sp)
        end select
      end associate
    end do
    ad_eval=tape(h)%x(1,1)
    if(.not.finite(ad_eval))call abort_ad('nonfinite output')
    last_output=h
    last_backward=0
  end function

  real(c_float) function ad_read(handle,row,col,which) bind(c,name='fpp_ad_read')
    integer(i64),value :: handle,row,col
    integer(c_int),value :: which
    integer i
    i=index_of(handle)
    associate(t=>tape(i))
      if(row<0.or.row>=t%n.or.col<0.or.col>=t%m)call abort_ad('index out of bounds')
      if(which==0)then
        if(.not.t%initialized.and.(last_output==0.or..not.t%active))call abort_ad('value unavailable')
        ad_read=t%x(col+1,row+1)
      else
        if(last_backward==0.or..not.t%has_grad)call abort_ad('gradient unavailable')
        ad_read=t%g(col+1,row+1)
      end if
    end associate
  end function

  subroutine accumulate(i)
    integer,intent(in)::i
    if(.not.tape(i)%has_grad)then
      tape(i)%g=0
      tape(i)%has_grad=.true.
    end if
  end subroutine

  subroutine bias_grad(target,dy)
    real(sp),intent(inout),contiguous :: target(:)
    real(sp),intent(in),contiguous :: dy(:,:)
    real(sp) delta(256)
    integer j,lo,hi,k
    do lo=1,size(target),256
      hi=min(size(target),lo+255)
      k=hi-lo+1
      delta(:k)=0
      do j=1,size(dy,2)
        delta(:k)=delta(:k)+dy(lo:hi,j)
      end do
      target(lo:hi)=target(lo:hi)+delta(:k)
    end do
  end subroutine

  subroutine relu_grad(dx,x,dy,previous)
    real(sp),contiguous,intent(inout)::dx(:,:)
    real(sp),contiguous,intent(in)::x(:,:),dy(:,:)
    logical,intent(in)::previous
    if(previous)then
      dx=merge(dx+dy,dx,x>0.0_sp)
    else
      dx=merge(dy,0.0_sp,x>0.0_sp)
    end if
  end subroutine

  integer(c_int) function ad_backward(head) bind(c,name='fpp_ad_backward')
    integer(i64),value :: head
    integer h,i,a,b
    real(sp) scale
    h=index_of(head)
    if(h/=last_output.or.last_backward/=0)call abort_ad('evaluate before backward')
    if(.not.tape(h)%needs.or.size(tape(h)%x)/=1)call abort_ad('differentiable scalar required')
    tape(h)%g=1
    tape(h)%has_grad=.true.
    do i=h,1,-1
      if(.not.tape(i)%has_grad)cycle
      associate(t=>tape(i))
        a=t%a;b=t%b
        select case(t%op)
        case(mm)
          if(tape(a)%needs)then
            call product(tape(b)%x,t%g,tape(a)%g,.true.,.false.,tape(a)%has_grad)
            tape(a)%has_grad=.true.
          end if
          if(tape(b)%needs)then
            call product(t%g,tape(a)%x,tape(b)%g,.false.,.true.,tape(b)%has_grad)
            tape(b)%has_grad=.true.
          end if
        case(plus)
          if(tape(a)%needs)then
            if(tape(a)%has_grad)then
              tape(a)%g=tape(a)%g+t%g
            else
              tape(a)%g=t%g
              tape(a)%has_grad=.true.
            end if
          end if
          if(tape(b)%needs)then
            call accumulate(b)
            if(tape(b)%n==1)then
              call bias_grad(tape(b)%g(:,1),t%g)
            else
              tape(b)%g=tape(b)%g+t%g
            end if
          end if
        case(relu)
          call relu_grad(tape(a)%g,tape(a)%x,t%g,tape(a)%has_grad)
          tape(a)%has_grad=.true.
        case(hadamard)
          if(tape(a)%needs)then
            call accumulate(a)
            tape(a)%g=tape(a)%g+t%g*tape(b)%x
          end if
          if(tape(b)%needs)then
            call accumulate(b)
            tape(b)%g=tape(b)%g+t%g*tape(a)%x
          end if
        case(hyperbolic)
          call accumulate(a)
          tape(a)%g=tape(a)%g+t%g*(1.0_sp-t%x*t%x)
        case(sig)
          call accumulate(a)
          tape(a)%g=tape(a)%g+t%g*t%x*(1.0_sp-t%x)
        case(swish)
          call accumulate(a)
          tape(a)%g=tape(a)%g+t%g*(t%aux+t%x*(1.0_sp-t%aux))
        case(transposed)
          call accumulate(a)
          tape(a)%g=tape(a)%g+transpose(t%g)
        case(mse)
          scale=2.0_sp*t%g(1,1)/real(size(tape(a)%x),sp)
          if(tape(a)%needs)then
            call accumulate(a)
            tape(a)%g=tape(a)%g+scale*(tape(a)%x-tape(b)%x)
          end if
          if(tape(b)%needs)then
            call accumulate(b)
            tape(b)%g=tape(b)%g+scale*(tape(b)%x-tape(a)%x)
          end if
        case(ce)
          call accumulate(a)
          scale=t%g(1,1)/real(tape(a)%n,sp)
          tape(a)%g=tape(a)%g+scale*t%aux
        end select
      end associate
    end do
    last_backward=h
    ad_backward=0
  end function
