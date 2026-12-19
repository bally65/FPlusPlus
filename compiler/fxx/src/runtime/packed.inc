! A packed tensor has a small little-endian header and a row-major payload.
! Integer groups never straddle rows. Floating conversion operates on bits.
integer function fpp_round_shift(value,discard) result(q)
  integer,intent(in)::value,discard
  integer rest,half
  q=shiftr(value,discard)
  half=shiftl(1,discard-1)
  rest=ibits(value,0,discard)
  if(rest>half.or.(rest==half.and.btest(q,0)))q=q+1
end function

integer function fpp_f16(x,mode) result(bits)
  real(4),intent(in)::x
  integer,intent(in)::mode
  integer raw,s,e,m,v
  raw=transfer(x,0)
  s=iand(shiftr(raw,16),32768)
  e=ibits(raw,23,8)
  m=ibits(raw,0,23)
  if(mode==2)then
    if(e==255.and.m/=0)then
      bits=ior(s,32704)
    else
      bits=ior(s,fpp_round_shift(ibits(raw,0,31),16))
    end if
    return
  end if
  if(e==255.and.m/=0)then
    v=32256
  else if(e>142)then
    v=31744
  else if(e>=113)then
    v=1024*(e-112)+fpp_round_shift(m,13)
  else if(e>=102)then
    v=fpp_round_shift(m+8388608,126-e)
  else
    v=0
  end if
  bits=ior(s,v)
end function

real(4) function fpp_from16(bits,mode) result(x)
  integer,intent(in)::bits,mode
  integer s,e,m,v
  if(mode==2)then
    v=shiftl(bits,16)
    if(ibits(v,23,8)==255.and.ibits(v,0,23)/=0)v=ibset(v,22)
  else
    s=shiftl(iand(bits,32768),16)
    e=ibits(bits,10,5)
    m=ibits(bits,0,10)
    if(e==31)then
      v=ior(2139095040,shiftl(m,13))
      if(m/=0)v=ibset(v,22)
    else if(e>0)then
      v=ior(shiftl(e+112,23),shiftl(m,13))
    else if(m==0)then
      v=0
    else
      e=113
      do while(m<1024)
        m=2*m
        e=e-1
      end do
      v=ior(shiftl(e,23),shiftl(m-1024,13))
    end if
    v=ior(s,v)
  end if
  x=transfer(v,0.0_4)
end function

subroutine fp_write(buf,p,x,n)
  character(*),intent(inout)::buf
  integer,intent(inout)::p
  integer,intent(in)::x,n
  integer i
  do i=0,n-1
    buf(p:p)=achar(ibits(x,i*8,8))
    p=p+1
  end do
end subroutine

integer function fp_read(buf,p,n) result(x)
  character(*),intent(in)::buf
  integer,intent(inout)::p
  integer,intent(in)::n
  integer i
  x=0
  do i=0,n-1
    x=ior(x,shiftl(iachar(buf(p:p)),8*i))
    p=p+1
  end do
end function

integer function fp_bytes(dims,mode,g,line) result(bytes)
  integer(8),intent(in)::dims(:),g
  integer,intent(in)::mode,line
  integer(8) total,width,row,groups,tail
  integer n
  n=tensor_count(dims,line)
  if(n==0)call fpp_error("empty packed tensor",line)
  total=12+4*size(dims)
  if(mode<=3)then
    if(g/=0)call fpp_error("unexpected packed group",line)
    total=total+merge(4_8,2_8,mode==3)*n
  else
    if(g<1.or.g>4096)call fpp_error("quantization group must be 1..4096",line)
    width=dims(size(dims))
    groups=width/g
    tail=mod(width,g)
    row=groups*(4+(mode*g+7)/8)
    if(tail>0)row=row+4+(mode*tail+7)/8
    total=total+(n/width)*row
  end if
  if(total>fpp_text_max)call fpp_error("packed tensor exceeds FPP_MAX_TEXT_BYTES",line)
  bytes=int(total)
end function

subroutine fp_header(buf,mode,rank,dims,g,p,line)
  character(*),intent(in)::buf
  integer,intent(in)::mode,rank,line
  integer(8),intent(out)::dims(rank)
  integer,intent(out)::g,p
  integer i,n
  if(len(buf)<12+4*rank)call fpp_error("truncated packed tensor header",line)
  if(buf(:4)/="FPT1".or.iachar(buf(5:5))/=mode.or.iachar(buf(6:6))/=0)call fpp_error("packed tensor format",line)
  p=7
  n=fp_read(buf,p,2)
  if(n/=rank)call fpp_error("packed tensor rank mismatch",line)
  g=fp_read(buf,p,4)
  do i=1,rank
    dims(i)=fp_read(buf,p,4)
  end do
  n=fp_bytes(dims,mode,int(g,8),line)
  if(n/=len(buf))call fpp_error("packed tensor length mismatch",line)
end subroutine

subroutine fp_pack(a,mode,group,buf,line)
  type(fpp_tensor),intent(in)::a
  integer,intent(in)::mode,line
  integer(8),intent(in)::group
  character(:),allocatable,intent(out)::buf
  integer n,p,i,g,first,last,q,top,lo,width,idx,rc,raw
  real(4) scale
  n=fp_bytes(int(a%dims,8),mode,group,line)
  allocate(character(n)::buf,stat=rc)
  if(rc/=0)call fpp_error("packed tensor allocation",line)
  g=int(group)
  buf(:4)="FPT1"
  buf(5:5)=achar(mode)
  buf(6:6)=achar(0)
  p=7
  call fp_write(buf,p,size(a%dims),2)
  call fp_write(buf,p,g,4)
  do i=1,size(a%dims)
    call fp_write(buf,p,a%dims(i),4)
  end do
  if(mode==3)then
    do i=0,size(a%x4)-1
      call fp_write(buf,p,transfer(a%x4(i),0),4)
    end do
    return
  end if
  if(mode==1.or.mode==2)then
    do i=0,size(a%x4)-1
      call fp_write(buf,p,fpp_f16(a%x4(i),mode),2)
    end do
    return
  end if
  top=shiftl(1,mode-1)-1
  width=a%dims(size(a%dims))
  do idx=0,size(a%x4)-1,width
    do first=idx,idx+width-1,g
      last=min(first+g,idx+width)-1
      scale=0
      do i=first,last
        raw=transfer(a%x4(i),0)
        if(ibits(raw,23,8)==255)call fpp_error("nonfinite quantized input",line)
        scale=max(scale,abs(a%x4(i)))
      end do
      if(scale==0)then
        scale=1
      else
        scale=max(tiny(1.0_4),scale/real(top,4))
        if(real(scale,8)*top>real(huge(1.0_4),8))scale=nearest(scale,-1.0_4)
      end if
      call fp_write(buf,p,transfer(scale,0),4)
      lo=0
      do i=first,last
        q=max(-top,min(top,nint(a%x4(i)/scale)))
        q=ibits(q,0,mode)
        if(mode==8)then
          call fp_write(buf,p,q,1)
        else if(mod(i-first,2)==0)then
          lo=q
          if(i==last)call fp_write(buf,p,lo,1)
        else
          call fp_write(buf,p,lo+16*q,1)
        end if
      end do
    end do
  end do
end subroutine

subroutine fp_group(buf,p,mode,count,y,line)
  character(*),intent(in)::buf
  integer,intent(inout)::p
  integer,intent(in)::mode,count,line
  real(4),intent(out)::y(0:count-1)
  integer i,q,raw,half,pair
  real(4) scale
  raw=fp_read(buf,p,4)
  if(raw<=0.or.ibits(raw,23,8)==255.or.ibits(raw,23,8)==0)call fpp_error("invalid quantization scale",line)
  scale=transfer(raw,0.0_4)
  half=shiftl(1,mode-1)
  if(real(scale,8)*(half-1)>real(huge(1.0_4),8))call fpp_error("unsafe quantization scale",line)
  pair=0
  do i=0,count-1
    if(mode==8)then
      q=fp_read(buf,p,1)
    else if(mod(i,2)==0)then
      pair=fp_read(buf,p,1)
      q=iand(pair,15)
      if(i==count-1.and.pair>15)call fpp_error("packed padding bits",line)
    else
      q=shiftr(pair,4)
    end if
    if(q==half)call fpp_error("reserved quantization code",line)
    if(q>half)q=q-2*half
    y(i)=real(q,4)*scale
  end do
end subroutine

subroutine fp_unpack(buf,mode,rank,a,line)
  character(*),intent(in)::buf
  integer,intent(in)::mode,rank,line
  type(fpp_tensor),intent(inout)::a
  integer(8) dims(rank)
  integer i,g,p,first,idx,width,n
  call fp_header(buf,mode,rank,dims,g,p,line)
  call tensor_allocate(a,dims,4,line)
  if(mode==3)then
    do i=0,size(a%x4)-1
      a%x4(i)=transfer(fp_read(buf,p,4),0.0_4)
    end do
    return
  end if
  if(mode==1.or.mode==2)then
    do i=0,size(a%x4)-1
      a%x4(i)=fpp_from16(fp_read(buf,p,2),mode)
    end do
    return
  end if
  width=int(dims(rank))
  do idx=0,size(a%x4)-1,width
    do first=idx,idx+width-1,g
      n=min(g,idx+width-first)
      call fp_group(buf,p,mode,n,a%x4(first:first+n-1),line)
    end do
  end do
end subroutine

subroutine fp_linear(a,buf,mode,y,line)
  type(fpp_tensor),intent(in)::a
  character(*),intent(in)::buf
  integer,intent(in)::mode,line
  type(fpp_tensor),intent(inout)::y
  integer(8) w(2),dims(size(a%dims))
  integer width,out,g,p,first,n,batch,neuron,row,i,j,k
  real(4) group(0:4095),val
  call fp_header(buf,mode,2,w,g,p,line)
  dims=int(a%dims,8)
  width=int(w(2))
  if(dims(size(dims))/=width)call fpp_error("quantized projection width",line)
  out=int(w(1))
  dims(size(dims))=out
  call tensor_allocate(y,dims,4,line)
  batch=size(a%x4)/width
  y%x4(:)=0
  do neuron=0,out-1
    do first=0,width-1,g
      n=min(g,width-first)
      call fp_group(buf,p,mode,n,group(:n-1),line)
      do row=0,batch-1
        j=row*out+neuron
        k=row*width+first
        val=y%x4(j)
        do i=0,n-1
          val=val+a%x4(k+i)*group(i)
        end do
        y%x4(j)=val
      end do
    end do
  end do
end subroutine
