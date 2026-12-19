  integer function int_width(id)result(bytes)
    character(*),intent(in)::id
    select case(id)
    case('i8');bytes=1
    case('i16');bytes=2
    case('i32');bytes=4
    case('i64');bytes=8
    case('u8');bytes=17
    case('u16');bytes=18
    case('u32');bytes=20
    case('u64');bytes=24
    case default;bytes=0
    end select
  end function
  logical function int_fits(n,width)
    integer(int64),intent(in)::n
    integer,intent(in)::width
    integer(int64)bound
    if(width>16)then
      int_fits=n>=0.and.int(n,16)<shiftl(1_16,8*(width-16))
      return
    end if
    int_fits=width==8
    if(int_fits)return
    bound=shiftl(1_int64,8*width-1)
    int_fits=n>=-bound.and.n<bound
  end function
  integer function int_literal(x,width)result(k)
    integer(int64),intent(in)::x
    integer,intent(in)::width
    if(width>16)then
      k=integer_wide(int(x,16),width)
      return
    end if
    if(.not.int_fits(x,width))call fail('integer overflow for i'//str(width*8))
    k=add(node(op='iconst',ival=x,ty=width,prec=8))
  end function
  integer function integer_wide(x,width)result(k)
    integer(16),intent(in)::x
    integer,intent(in)::width
    integer(16) limit
    if(width>16)then
      limit=shiftl(1_16,8*(width-16))
      if(x<0.or.x>=limit)call fail('unsigned integer overflow for u'//str(8*(width-16)))
    else
      limit=shiftl(1_16,8*width-1)
      if(x< -limit.or.x>=limit)call fail('integer overflow for i'//str(8*width))
    end if
    k=add(node(op='iconst',ival=x,ty=width,prec=8))
  end function
  subroutine fit_scalar(k,width)
    integer,intent(in)::k,width
    if(v(k)%ty==width)return
    if(v(k)%op=='iterator'.and.v(k)%ty==0.and.width==8)then
      if(allocated(text_of(k)%text))call fail('incompatible types, range defaults to f64. Try for '// &
        text_of(k)%text//': i64 in range(...)',1201)
    end if
    if(v(k)%ty==0.and.v(k)%prec==0.and.width>0)then
      if(int_fits(int(v(k)%x,int64),width))return
    end if
    call fail('incompatible types, use an explicit conversion',1201)
  end subroutine
  integer function result_type(a,b)result(t)
    integer,intent(in)::a,b
    if(v(a)%ty==v(b)%ty)then
      t=v(a)%ty;return
    end if
    if(v(a)%ty<0.or.v(b)%ty<0)call fail('incompatible value types')
    if(min(v(a)%ty,v(b)%ty)>0.and.((v(a)%ty>16).neqv.(v(b)%ty>16))) &
      call fail('signed and unsigned operands require an explicit conversion')
    t=max(v(a)%ty,v(b)%ty)
    if(v(a)%ty==0)call fit_scalar(a,t)
    if(v(b)%ty==0)call fit_scalar(b,t)
  end function
  integer function int_operation(op,a,b)result(k)
    character(*),intent(in)::op
    integer,intent(in)::a,b
    integer l,r,ty,code
    integer,allocatable::d(:)
    if(v(a)%ty<=0.and.v(b)%ty<=0)call fail('use a fixed-width integer operand')
    if(op=='shl'.or.op=='shr'.or.op=='ashr')then
      if(v(a)%ty<=0)call fail('shift requires a fixed-width left operand')
      if(v(b)%ty<0.or.(v(b)%ty==0.and.v(b)%prec/=0))call fail('shift count must be an integer')
      ty=v(a)%ty
    else
      ty=result_type(a,b)
    end if
    call broadcast_pair(a,b,l,r,d)
    select case(op)
    case('+');code=1
    case('-');code=2
    case('*');code=3
    case('idiv','//');code=4
    case('mod','%');code=5
    case('bit_and');code=6
    case('bit_or');code=7
    case('bit_xor');code=8
    case('shl');code=9
    case('shr');code=10
    case('ashr');code=11
    case('min');code=12
    case('max');code=13
    case('/')
      k=add(node(op='realdiv',a=l,b=r,d=d,prec=8));return
    case default;call fail('unknown integer operation')
    end select
    k=add(node(op='iop',a=l,b=r,d=d,prec=8,ty=ty))
    aux(k)=code
  end function
  integer function int_builtin(id,args,n)result(k)
    character(*),intent(in)::id
    integer,intent(in)::args(:),n
    integer a,b,w
    k=0;a=args(1);b=args(2);w=int_width(id)
    if(w/=0)then
      if(n/=1)call fail('expected one argument for '//id)
      if(v(a)%op=='const'.and.v(a)%prec==0)then
        k=int_literal(int(v(a)%x,int64),w)
      else if(v(a)%op=='iconst')then
        k=integer_wide(v(a)%ival,w)
      else if(v(a)%ty==w)then
        k=a
      else
        k=add(node(op='icast',a=a,d=v(a)%d,prec=8,ty=w))
      end if
      return
    end if
    select case(id)
    case('bit_and','bit_or','bit_xor','shl','shr','ashr','idiv','mod')
      if(n/=2)call fail('expected two arguments for '//id)
      k=int_operation(id,a,b);return
    case('bit_not','popcount')
      if(n/=1.or.v(a)%ty<=0)call fail(id//' requires a fixed-width integer')
      k=add(node(op=id,a=a,d=v(a)%d,prec=8,ty=v(a)%ty));return
    end select
    if(v(a)%ty<=0.and.v(b)%ty<=0)return
    select case(id)
    case('len','size','rank','dim','f32','f64','flatten','reshape','transpose','argmin','argmax')
      return
    case('abs')
      if(n/=1)call fail('abs expects one argument')
      k=add(node(op='iabs',a=a,d=v(a)%d,prec=8,ty=v(a)%ty))
    case('min','max')
      if(n==2)then
        k=int_operation(id,a,b)
      else if(n==1.and.v(a)%d(1)>0)then
        k=add(node(op=id//'val',a=a,prec=8,ty=v(a)%ty))
      else
        call fail('expected integer array or two operands')
      end if
    case('sum')
      if(n/=1.or.v(a)%d(1)==0)call fail('expected integer array')
      k=add(node(op='isum',a=a,prec=8,ty=merge(24,8,v(a)%ty>16)))
    case default
      call fail(id//' on fixed-width integers requires an explicit conversion')
    end select
  end function
