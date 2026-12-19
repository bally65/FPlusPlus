  pure integer function store_code(g,et)result(t)
    integer,intent(in)::g,et
    t=-10*g-et
    if(et>8)t=-31-(g-1)*4-(et-9)
  end function
  logical function is_store(i)
    integer,intent(in)::i
    is_store=v(i)%ty<=-11.and.v(i)%ty>=-38
  end function
  integer function group(i)
    integer,intent(in)::i
    group=(-v(i)%ty)/10
    if(v(i)%ty< -30)group=1+(-v(i)%ty-31)/4
  end function
  integer function element(i)
    integer,intent(in)::i
    element=mod(-v(i)%ty,10)
    if(v(i)%ty< -30)element=9+mod(-v(i)%ty-31,4)
  end function
  integer function store_read(a,key,keys)result(k)
    integer,intent(in)::a,key
    logical,intent(in)::keys
    integer et
    if(keys)then
      if(group(a)==1)call fail('key_at requires a dictionary or a set')
      call require_index(key)
      k=add(node(op='key_at',a=a,b=key,ty=text_kind,prec=8))
      return
    end if
    if(group(a)==1)then
      call require_index(key)
    else if(group(a)==2)then
      if(v(key)%ty/=text_kind)call fail('dictionary keys must be str')
    else
      call fail('use has or key_at for a set')
    end if
    et=element(a)
    k=add(node(op='fetch',a=a,b=key,ty=elem_type(et),prec=elem_prec(et)))
  end function
  integer function store_builtin(id,args,n)result(k)
    character(*),intent(in)::id
    integer,intent(in)::args(:),n
    integer a,b
    k=0;a=args(1);b=args(2)
    if(.not.is_store(a))return
    select case(id)
    case('join')
      if(n/=2.or.v(a)%ty/=-17.or.v(b)%ty/=text_kind)call fail('join expects list[str] and a separator')
      k=add(node(op='join_fields',a=a,b=b,ty=text_kind,prec=8))
    case('counts')
      if(n/=1.or.v(a)%ty/=-17)call fail('counts expects list[str]')
      k=add(node(op='count_fields',a=a,ty=-24,prec=8))
    case('len','size','capacity')
      if(n/=1)call fail('expected one collection')
      k=add(node(op=merge('capacity','length  ',id=='capacity'),a=a,ty=8,prec=8))
    case('has')
      if(group(a)==1.or.n/=2.or.v(b)%ty/=text_kind)call fail('has requires a dictionary or set and a string')
      k=add(node(op='has',a=a,b=b))
    case('key_at')
      if(n/=2)call fail('key_at needs a collection and an index')
      k=store_read(a,b,.true.)
    case('copy')
      if(n/=1)call fail('copy expects one argument')
      k=add(node(op='clone',a=a,ty=v(a)%ty,prec=8))
    case default
      call fail('unsupported collection operation '//id)
    end select
  end function
