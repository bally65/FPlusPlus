  pure integer function tensor_type(r,p)result(t)
    integer,intent(in)::r,p
    t=tensor_key-2*r-merge(1,0,p==8)
  end function
  logical function is_dynamic(k)
    integer,intent(in)::k
    is_dynamic=v(k)%ty<=tensor_key
  end function
  integer function axes(k)result(r)
    integer,intent(in)::k
    if(is_dynamic(k))then
      r=(tensor_key-v(k)%ty)/2
    else
      r=count(v(k)%d>0)
    end if
  end function
  integer function items(ids)result(k)
    integer,intent(in)::ids(:)
    integer i
    k=0
    do i=1,size(ids)
      k=add(node(op='item',a=k,b=ids(i)))
    end do
  end function
  integer function runtime_value(a,p)result(k)
    integer,intent(in)::a,p
    integer prec,r
    if(library)call fail('runtime tensors require program mode')
    if(is_dynamic(a))then
      k=a;return
    end if
    if(v(a)%ty/=0)call fail('runtime tensors require real operands')
    r=axes(a);prec=v(a)%prec
    if(prec==0)prec=p
    k=add(node(op='tensor_wrap',a=a,ty=tensor_type(r,prec),prec=prec))
  end function
  integer function runtime_binary(op,a,b)result(k)
    character(*),intent(in)::op
    integer,intent(in)::a,b
    integer x,y,ra,rb,r,p
    p=max(4,v(a)%prec,v(b)%prec)
    x=runtime_value(a,p);y=runtime_value(b,p)
    ra=axes(x);rb=axes(y);r=max(ra,rb)
    if(op=='matmul')then
      if(min(ra,rb)==0)call fail('expected matrix or vector operands')
      r=max(0,ra-2,rb-2)+merge(1,0,ra>1)+merge(1,0,rb>1)
      if(r==0)then
        k=add(node(op='tensor_reduce',a=x,b=y,prec=p));text_of(k)%text='dot'
      else
        k=add(node(op='tensor_mat',a=x,b=y,ty=tensor_type(r,p),prec=p))
        if(v(x)%prec==v(y)%prec)use_dense_leaf(p)=.true.
      end if
      return
    end if
    if(op=='%'.or.op=='//')call fail('integer operation on a floating tensor')
    k=add(node(op='tensor_bin',a=x,b=y,ty=tensor_type(r,p),prec=p))
    text_of(k)%text=op
  end function
  integer function require_vector64(a,r)result(k)
    integer,intent(in)::a,r
    if(v(a)%prec/=8.or.axes(a)/=r)call fail('expected an FP64 tensor of rank '//str(r))
    k=runtime_value(a,8)
  end function
  integer function lane_reduction(id,args,n)result(k)
    character(*),intent(in)::id
    integer,intent(in)::args(:),n
    integer a,p,width
    if(library)call fail('lanes requires program mode')
    if(n/=2.or.(id/='sum'.and.id/='mean'))call fail('expected sum or mean with lanes')
    a=args(1)
    if(axes(a)<1.or.(.not.is_dynamic(a).and.v(a)%ty/=0))call fail('lanes expects a real array')
    width=whole(args(2),.false.)
    if(width>32.or.iand(width,width-1)/=0)call fail('lanes must be 1, 2, 4, 8, 16 or 32')
    p=max(v(a)%prec,4)
    a=runtime_value(a,p)
    k=add(node(op='tensor_reduce',a=a,prec=p))
    aux(k)=width
    text_of(k)%text=id
  end function

  integer function axis_reduction(id,args,n)result(k)
    character(*),intent(in)::id
    integer,intent(in)::args(:),n
    integer a,b,keep,p,r,output,ty
    select case(id)
    case('sum','mean','min','max','argmin','argmax','norm','variance','stddev')
      continue
    case default
      call fail('axis requires a reduction')
    end select
    if(library)call fail('axis reduction requires program mode')
    if(n<2.or.n>3)call fail('expected an array, axis and optional keepdims')
    a=args(1);b=args(2);r=axes(a)
    if(r<1.or.(.not.is_dynamic(a).and.v(a)%ty/=0))call fail('axis reduction expects a real array')
    call require_index(b)
    if(v(b)%op=='const'.and.v(b)%prec==0)then
      if(v(b)%x< -r.or.v(b)%x>=r)call fail('reduction axis out of range')
    end if
    keep=0
    if(n==3)keep=whole(args(3),.true.)
    if(keep>1)call fail('expected keepdims=0 or keepdims=1')
    p=max(v(a)%prec,4)
    a=runtime_value(a,p)
    if(id=='argmin'.or.id=='argmax')p=8
    output=r-1+keep
    ty=0
    if(output>0)ty=tensor_type(output,p)
    k=add(node(op='tensor_axis',a=a,b=b,ty=ty,prec=p))
    aux(k)=keep
    text_of(k)%text=id
  end function

  integer function runtime_builtin(id,args,n)result(k)
    character(*),intent(in)::id
    integer,intent(in)::args(:),n
    integer a,b,p,r,j,first,x,y,indices
    logical dynamic
    k=0;a=args(1);b=args(2);p=max(4,v(a)%prec)
    select case(id)
    case('pack_f16','pack_bf16','pack_f32','quantize_i4','quantize_i8')
      if(n/=merge(1,2,id(:4)=='pack').or.axes(a)<1.or.v(a)%prec==8)call fail(id//' needs an FP32 array')
      x=runtime_value(a,4)
      if(n==2)call require_index(b)
      k=add(node(op='tensor_pack',a=x,b=b,ty=bytes_kind,prec=8))
      if(id=='pack_f16')aux(k)=1
      if(id=='pack_bf16')aux(k)=2
      if(id=='pack_f32')aux(k)=3
      if(id=='quantize_i4')aux(k)=4
      if(id=='quantize_i8')aux(k)=8
      return
    case('unpack_f16','unpack_bf16','unpack_f32','dequantize_i4','dequantize_i8')
      if(library.or.n/=2.or.v(a)%ty/=bytes_kind)call fail(id//' needs bytes and a literal rank')
      r=whole(b,.false.)
      if(r>max_rank)call fail('rank exceeds FPP_MAX_RANK')
      k=add(node(op='tensor_unpack',a=a,ty=tensor_type(r,4),prec=4))
      if(id=='unpack_f16')aux(k)=1
      if(id=='unpack_bf16')aux(k)=2
      if(id=='unpack_f32')aux(k)=3
      if(id=='dequantize_i4')aux(k)=4
      if(id=='dequantize_i8')aux(k)=8
      return
    case('qlinear_i4','qlinear_i8')
      r=axes(a)
      if(n/=2.or.r<1.or.v(a)%prec==8.or.v(b)%ty/=bytes_kind)call fail(id//' expects an FP32 array and packed bytes')
      x=runtime_value(a,4)
      k=add(node(op='tensor_qlinear',a=x,b=b,ty=tensor_type(r,4),prec=4))
      aux(k)=merge(4,8,id=='qlinear_i4')
      return
    case('xor_or_ordered64','xor_exact_ok64')
      if(n/=2)call fail('expected two FP64 matrices')
      x=require_vector64(a,2)
      y=require_vector64(b,2)
      if(id=='xor_exact_ok64')then
        k=add(node(op='tensor_xor_ok',a=x,b=y,prec=8))
      else
        k=add(node(op='tensor_guarded',a=x,b=y,prec=8,ty=tensor_type(2,8)))
      end if
      use_dense_leaf(8)=.true.
      return
    case('walsh64')
      r=axes(a)
      if(n/=1.or.r<1.or.r>2)call fail('walsh64 expects one vector or matrix')
      x=require_vector64(a,r)
      k=add(node(op='tensor_walsh',a=x,prec=8,ty=tensor_type(r,8)))
      return
    case('xor_matmul64')
      r=axes(b)
      if(n/=2.or.r<1.or.r>2)call fail('xor_matmul64 expects a generator and a vector or matrix')
      x=require_vector64(a,1)
      y=require_vector64(b,r)
      k=add(node(op='tensor_xor',a=x,b=y,prec=8,ty=tensor_type(r,8)))
      return
    case('fft_radix2')
      if(n/=2)call fail('fft_radix2 expects interleaved input and roots')
      x=require_vector64(a,2)
      y=require_vector64(b,2)
      k=add(node(op='tensor_fft',a=x,b=y,prec=8,ty=tensor_type(2,8)))
      return
    case('band_mv64')
      if(n/=2)call fail('band_mv64 expects a 3-row strip and a vector')
      x=require_vector64(a,2)
      y=require_vector64(b,1)
      k=add(node(op='tensor_band',a=x,b=y,prec=8,ty=tensor_type(1,8)))
      return
    case('csr_mv64')
      if(n/=4.or.v(a)%ty/=-14.or.v(b)%ty/=-14)call fail('csr_mv64 expects two list[i64] and two FP64 vectors')
      x=require_vector64(args(3),1)
      y=require_vector64(args(4),1)
      indices=items([a,b,x])
      k=add(node(op='tensor_csr',a=indices,b=y,prec=8,ty=tensor_type(1,8)))
      return
    end select
    if(id=='dynamic')then
      if(n/=1.or.axes(a)==0)call fail('dynamic requires an array')
      k=runtime_value(a,p);return
    end if
    if(id=='ones'.or.id=='zeros'.or.id=='arange'.or.id=='reshape')then
      first=merge(2,1,id=='reshape');r=n-first+1
      if(r<1)call fail('invalid number of tensor dimensions')
      if(r>max_rank)call fail('rank exceeds FPP_MAX_RANK='//str(max_rank))
      dynamic=(first==2.and.is_dynamic(a))
      do j=first,n
        call require_index(args(j))
        if(v(args(j))%op=='const'.and.v(args(j))%prec==0)then
          if(array_preview.and.first==2.and.v(args(j))%x==-1)then
            dynamic=.true.
          else if(array_preview.and.v(args(j))%x==0)then
            ! Zero is a padding sentinel in static shapes. Materialize a descriptor.
            dynamic=.true.
          else if(v(args(j))%x<=0)then
            call fail('invalid size or index')
          end if
        else
          dynamic=.true.
        end if
      end do
      if(.not.dynamic)return
      if(library)call fail('runtime sizes require program mode')
      x=0
      if(first==2)then
        x=runtime_value(a,p)
      else
        p=4
      end if
      indices=items(args(first:n))
      k=add(node(op='tensor_init',a=x,b=indices,ty=tensor_type(r,p),prec=p))
      text_of(k)%text=id
      return
    end if
    if(.not.is_dynamic(a).and..not.is_dynamic(b))return
    r=axes(a)
    select case(id)
    case('matmul','atan2','hypot')
      if(n/=2)call fail('expected two tensor operands')
      k=runtime_binary(id,a,b)
    case('dot')
      if(n/=2.or.r/=axes(b).or.r==0)call fail('dot shapes differ')
      p=max(p,v(b)%prec);x=runtime_value(a,p);y=runtime_value(b,p)
      k=add(node(op='tensor_reduce',a=x,b=y,prec=p));text_of(k)%text=id
    case('sum','mean','min','max','variance','stddev','norm','argmin','argmax')
      if(n==2.and.(id=='min'.or.id=='max'))then
        k=runtime_binary(id,a,b);return
      end if
      if(n/=1)call fail('expected one tensor')
      if(id=='argmin'.or.id=='argmax')p=8
      k=add(node(op='tensor_reduce',a=a,prec=p));text_of(k)%text=id
    case('len','rank','size','dim')
      if(n/=merge(2,1,id=='dim'))call fail('wrong dimension query')
      if(id=='dim')call require_index(b)
      if(id=='len'.and.r==0)call fail('rank-zero tensor has no length')
      if(id=='rank')then
        k=literal(real(r,real64),0)
      else
        k=add(node(op='tensor_dim',a=a,b=b,ty=8,prec=8));text_of(k)%text=id
      end if
    case('flatten','transpose','softmax','log_softmax','f32','f64','abs','sqrt','exp','relu','tanh','sin','cos', &
        'atan','tan','asin','acos','sinh','cosh','log','log10','erf','sigmoid','isfinite','isnan','isinf','signbit', &
        'ceil','floor','trunc','round')
      if(n/=1)call fail('expected one tensor')
      if(id=='flatten')r=1
      if(id=='transpose'.and.r<2)call fail('transpose requires at least two axes')
      if((id=='softmax'.or.id=='log_softmax').and.r==0)call fail('softmax requires an axis')
      if(id=='f32')p=4
      if(id=='f64')p=8
      k=add(node(op='tensor_unary',a=a,ty=tensor_type(r,p),prec=p))
      text_of(k)%text=id
    case default
      call fail('unsupported runtime tensor operation '//id)
    end select
  end function
