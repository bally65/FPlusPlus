! A 16-by-32 SIMD tile. Pad output classes to 32 only for the final projection.
subroutine vision_linear(gid, x, weights_t, y, shape) bind(C)
  use iso_c_binding
  implicit none
  include 'fgpu.inc'
  integer(c_int),value :: gid
  real(c_float) :: x(0:*),weights_t(0:*),y(0:*)
  integer(c_int) :: shape(0:*)
  integer(c_int) :: row,col,n,k,j
  real(c_float) :: a,b,acc
  row=fg_tgid_y()*16
  col=fg_sgid()*32
  k=shape(0)
  n=shape(1)
  acc=fg_nax_zero()
  do j=0,k-1,16
    a=fg_nax_load_a(x(row*k+j),k)
    b=fg_nax_load_bt(weights_t(col*k+j),k)
    acc=fg_nax_mma_bt(a,b,acc)
  end do
  call fg_nax_store(acc,y(row*n+col),n)
end subroutine

subroutine vision_relu(i,x,bias,shape) bind(C)
  use iso_c_binding
  implicit none
  integer(c_int),value :: i
  integer(c_int) :: shape(0:*)
  real(c_float) :: x(0:*),bias(0:*)
  x(i)=max(0.0_c_float,x(i)+bias(mod(i,shape(1))))
end subroutine

subroutine vision_pack(i,x,bias,scores) bind(C)
  use iso_c_binding
  implicit none
  integer(c_int),value :: i
  real(c_float) :: x(0:*),bias(0:*),scores(0:*)
  scores(i)=x((i/10)*32+mod(i,10))+bias(mod(i,10))
end subroutine

! Cross correlation on grayscale images, zero padding, bias and ReLU.
! This standalone primitive is checked against a CPU convolution separately.
subroutine vision_conv3(i,x,w,b,y,shape) bind(C)
  use iso_c_binding
  implicit none
  integer(c_int),value :: i
  real(c_float) :: x(0:*),w(0:*),b(0:*),y(0:*)
  integer(c_int) :: shape(0:*)
  integer(c_int) :: h,width,channels,pixel,c,r,s,row,col,im,ii,jj
  real(c_float) :: val
  h=shape(0)
  width=shape(1)
  channels=shape(2)
  pixel=i/channels
  c=mod(i,channels)
  row=mod(pixel/width,h)
  col=mod(pixel,width)
  im=pixel/(width*h)
  val=b(c)
  do r=0,2
    ii=row+r-1
    do s=0,2
      jj=col+s-1
      if(ii>=0.and.ii<h.and.jj>=0.and.jj<width)then
        val=val+x((im*h+ii)*width+jj)*w(9*c+3*r+s)
      end if
    end do
  end do
  y(i)=max(val,0.0_c_float)
end subroutine
