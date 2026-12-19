! Rows are laid out with the last axis contiguous. Reduce the chosen
! dimension in increasing index order, including for a runtime axis.
subroutine tensor_axis_fold(a,raw,keep,op,p,line,z)
  type(fpp_tensor),intent(in)::a
  type(fpp_tensor),intent(inout)::z
  integer(8),intent(in)::raw
  integer,intent(in)::p,line
  logical,intent(in)::keep
  character(*),intent(in)::op
  integer axis,r,n,outer,inner,q,i,j,l,base,out,h,k
  integer(8),allocatable::dims(:)
  logical wide
  real(8) number,extreme
  r=size(a%dims)
  if(raw< -int(r,8).or.raw>=r)call fpp_error("reduction axis out of range",line)
  axis=int(raw)+1
  if(axis<=0)axis=axis+r
  if(keep.or.r==1)then
    dims=int(a%dims,8)
    dims(axis)=1
  else
    dims=int([a%dims(:axis-1),a%dims(axis+1:)],8)
  end if
  call tensor_allocate(z,dims,p,line)
  n=a%dims(axis)
  if(array_preview.and.any(dims==0))return
  if(array_preview.and.n==0)then
    select case(op)
    case('sum','norm')
      number=0.0_8
    case('mean','variance','stddev')
      number=transfer(int(z'7ff8000000000000',8),number)
    case default
      call fpp_error("empty reduction has no extremum",line)
      return
    end select
    if(allocated(z%x8))then
      z%x8(:)=number
    else
      z%x4(:)=real(number,4)
    end if
    return
  end if
  outer=product(a%dims(:axis-1))
  inner=product(a%dims(axis+1:))
  wide=allocated(a%x8)
  if(op=='sum'.or.op=='mean')then
    if(wide)then
      do q=0,outer-1
        out=q*inner
        base=out*n
        z%x8(out:out+inner-1)=0
        do l=0,n-1
          do j=0,inner-1
            z%x8(out+j)=z%x8(out+j)+a%x8(base+l*inner+j)
          end do
        end do
      end do
      if(op=='mean')z%x8(:)=z%x8(:)/real(n,8)
    else
      do q=0,outer-1
        out=q*inner
        base=out*n
        z%x4(out:out+inner-1)=0
        do l=0,n-1
          do j=0,inner-1
            z%x4(out+j)=z%x4(out+j)+a%x4(base+l*inner+j)
          end do
        end do
      end do
      if(op=='mean')z%x4(:)=z%x4(:)/real(n,4)
    end if
    return
  end if
  do q=0,outer-1
    do j=0,inner-1
      base=q*n*inner+j
      out=q*inner+j
      select case(op)
      case('min','max','argmin','argmax')
        h=0
        if(wide)then
          extreme=a%x8(base)
        else
          extreme=a%x4(base)
        end if
        do l=1,n-1
          if(extreme/=extreme)exit
          k=base+l*inner
          if(wide)then
            number=a%x8(k)
          else
            number=a%x4(k)
          end if
          if(number/=number.or.((op=='min'.or.op=='argmin').and.number<extreme).or. &
              ((op=='max'.or.op=='argmax').and.number>extreme))then
            extreme=number
            h=l
          end if
        end do
        number=extreme
        if(op=='argmax'.or.op=='argmin')number=real(h,8)
      case('variance','stddev','norm')
        call fpp_axis_moment(a,base,inner,n,op,number)
      case default
        call fpp_error("unknown axis operation",line)
      end select
      if(p==8)then
        z%x8(out)=number
      else
        z%x4(out)=real(number,4)
      end if
    end do
  end do
end subroutine

subroutine fpp_axis_moment(a,base,stride,n,op,z)
  type(fpp_tensor),intent(in)::a
  integer,intent(in)::base,stride,n
  character(*),intent(in)::op
  real(8),intent(out)::z
  real(8) value,mag,shift,center,diff,ss
  integer k,i
  logical wide
  wide=allocated(a%x8)
  mag=0
  do i=0,n-1
    k=base+i*stride
    if(wide)then
      value=a%x8(k)
    else
      value=a%x4(k)
    end if
    if(value/=value)then
      z=value
      return
    end if
    mag=max(mag,abs(value))
  end do
  if(mag==0)then
    z=0
    return
  end if
  if(mag>huge(1.0_8))then
    z=mag
    if(op/='norm')z=mag-mag
    return
  end if
  mag=scale(0.5_8,exponent(mag))
  shift=0
  center=0
  if(op/='norm')then
    if(wide)then
      shift=a%x8(base)/mag
    else
      shift=real(a%x4(base),8)/mag
    end if
    do i=0,n-1
      k=base+i*stride
      if(wide)then
        value=a%x8(k)
      else
        value=a%x4(k)
      end if
      center=center+(value/mag-shift)
    end do
    center=center/n
  end if
  ss=0
  do i=0,n-1
    k=base+i*stride
    if(wide)then
      value=a%x8(k)
    else
      value=a%x4(k)
    end if
    diff=(value/mag-shift)-center
    ss=ss+diff*diff
  end do
  if(op/='norm')ss=ss/n
  z=mag*sqrt(ss)
  if(op=='variance')z=z*z
end subroutine
