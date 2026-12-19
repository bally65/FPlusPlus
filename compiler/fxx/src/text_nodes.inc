  logical function is_text(k)
    integer,intent(in)::k
    is_text=v(k)%ty==text_kind.or.v(k)%ty==bytes_kind
  end function
  subroutine require_index(k)
    integer,intent(in)::k
    if(v(k)%ty<0.or.v(k)%d(1)/=0)call fail('index must be a numeric scalar')
  end subroutine
  integer function as_condition(k)result(t)
    integer,intent(in)::k
    t=k
    if(v(k)%ty==ptr_kind)call fail("test a pointer with is_null")
    if(is_record(k))call fail('compare an enum or use a struct field as condition')
    if(is_store(k))t=add(node(op='length',a=k,ty=8,prec=8))
    if(is_text(k))t=add(node(op='byte_len',a=k,ty=8,prec=8))
  end function
  integer function text_operator(op,a,b)result(k)
    character(*),intent(in)::op
    integer,intent(in)::a,b
    integer x,y
    select case(op)
    case('+')
      if(v(a)%ty/=v(b)%ty)call fail('concatenation requires two strings or two byte strings')
      k=add(node(op='concat',a=a,b=b,ty=v(a)%ty,prec=8))
    case('*')
      x=a;y=b
      if(.not.is_text(a))then
        x=b;y=a
      end if
      call require_index(y)
      k=add(node(op='repeat',a=x,b=y,ty=v(x)%ty,prec=8))
    case default
      call fail('unsupported text operation '//op)
    end select
  end function
  integer function text_builtin(id,args,n)result(k)
    character(*),intent(in)::id
    integer,intent(in)::args(:),n
    integer a,b,ty,j
    k=0;a=args(1);b=args(2)
    select case(id)
    case('byte_chr','base64_encode','format_fixed','format_shortest','format_general')
      if(.not.m1_profile)call fail(id//' requires --std=m1')
      select case(id)
      case('byte_chr')
        if(n/=1)call fail('byte_chr expects one byte value')
        call require_index(a)
        k=add(node(op=id,a=a,ty=bytes_kind,prec=8))
      case('base64_encode')
        if(n/=1.or.v(a)%ty/=bytes_kind)call fail('base64_encode expects bytes')
        k=add(node(op=id,a=a,ty=text_kind,prec=8))
      case('format_shortest')
        if(n/=1.or.v(a)%ty/=0.or.v(a)%d(1)/=0.or.v(a)%prec==0)call fail('format_shortest expects one real scalar')
        k=add(node(op=id,a=a,ty=text_kind,prec=8))
      case('format_fixed','format_general')
        if(n/=2.or.v(a)%ty/=0.or.v(a)%d(1)/=0)call fail(id//' expects a real scalar and digit count')
        call require_index(b)
        k=add(node(op=id,a=a,b=b,ty=text_kind,prec=8))
      end select
    case('words','split','splitlines','read_lines')
      if(n<1.or.v(a)%ty/=text_kind)call fail(id//' expects str')
      if(id=='split'.and.n==2)then
        if(v(b)%ty/=text_kind)call fail('split separator must be str')
      else if(n/=1)then
        call fail('incorrect argument count for '//id)
      end if
      if(id=='read_lines')a=add(node(op='read_text',a=a,ty=text_kind,prec=8))
      k=add(node(op='fields',a=a,b=b,ty=-17,prec=8))
      aux(k)=1
      if(n==2)aux(k)=0
      if(id=='splitlines'.or.id=='read_lines')aux(k)=2
    case('startswith','endswith')
      if(n/=2.or.v(a)%ty/=text_kind.or.v(b)%ty/=text_kind)call fail(id//' expects two strings')
      k=add(node(op=id,a=a,b=b,prec=4))
    case('strip')
      if(n/=1.or.v(a)%ty/=text_kind)call fail('strip expects str')
      k=add(node(op='strip_text',a=a,ty=text_kind,prec=8))
    case('text_arg')
      if(n<1.or.n>2)call fail('expected text_arg(index[, default])')
      j=whole(a,.false.)
      if(n==2.and.v(b)%ty/=text_kind)call fail('text_arg default must be str')
      k=add(node(op='text_arg',a=b,x=real(j,real64),prec=8,ty=text_kind))
    case('read_text','read_bytes','file_exists')
      if(n/=1.or.v(a)%ty/=text_kind)call fail('expected a string path')
      ty=merge(text_kind,bytes_kind,id=='read_text')
      if(id=='file_exists')ty=0
      k=add(node(op=id,a=a,ty=ty,prec=8))
    case('str','bytes')
      if(n/=1.or.v(a)%d(1)>0)call fail(id//' expects a scalar')
      if(id=='bytes'.and..not.is_text(a))call fail('bytes expects text')
      ty=merge(text_kind,bytes_kind,id=='str')
      k=add(node(op=id,a=a,ty=ty,prec=8))
    case('ord','byte_len','hex')
      if(n/=1.or..not.is_text(a))call fail(id//' expects a string')
      if(id=='ord'.and.v(a)%ty/=text_kind)call fail('ord expects str')
      k=add(node(op=id,a=a,prec=8,ty=merge(text_kind,8,id=='hex')))
    case('chr')
      if(n/=1)call fail('chr expects a scalar')
      call require_index(a)
      k=add(node(op=id,a=a,prec=8,ty=text_kind))
    case('find')
      if(n/=2.or..not.is_text(a).or.v(a)%ty/=v(b)%ty)call fail('find expects matching strings')
      k=add(node(op=id,a=a,b=b,prec=8,ty=8))
    case default
      if(.not.is_text(a).and..not.is_text(b))return
      if(n/=1.or..not.is_text(a))call fail('invalid text argument')
      select case(id)
      case('len')
        k=add(node(op='text_len',a=a,prec=8,ty=8))
      case('f32','f64')
        if(v(a)%ty/=text_kind)call fail('decode bytes before conversion')
        k=add(node(op='parse_real',a=a,prec=merge(8,4,id=='f64')))
      case('i8','i16','i32','i64','u8','u16','u32','u64')
        if(v(a)%ty/=text_kind)call fail('decode bytes before conversion')
        k=add(node(op='parse_int',a=a,prec=8,ty=int_width(id)))
      case default
        call fail('invalid text argument to '//id)
      end select
    end select
    if(library)call fail('text requires program mode')
  end function
