  integer function collection_type(id)result(t)
    character(*),intent(in)::id
    integer et
    character(:),allocatable::item
    character(5),parameter::kinds(12)=[character(5)::'i8','i16','i32','i64','f32','f64','str','bytes','u8','u16','u32','u64']
    call need('[');item=ident()
    if(id=='set')then
      if(item/='str')call fail('set supports str keys')
      call need(']');t=-30;return
    end if
    if(id=='dict')then
      if(item/='str')call fail('dictionary keys must be str')
      call need(',');item=ident()
    end if
    call need(']')
    et=findloc(kinds,item,dim=1)
    if(et==0)call fail('unsupported collection element type '//item)
    t=store_code(merge(1,2,id=='list'),et)
  end function
  integer function lookup_var(id)result(k)
    character(*),intent(in)::id
    integer j
    j=bound_slot(id,.false.)
    if(j>0)then
      k=binding(j);return
    end if
    k=0
    call fail('undefined variable '//id,1101)
  end function
  integer function store_value(a,b)result(k)
    integer,intent(in)::a,b
    integer e
    e=element(a)
    if(e<1.or.e>size(elem_type))call fail('not a value collection')
    k=typed_value(b,elem_type(e),elem_prec(e))
  end function
  recursive subroutine mutate_store(id)
    character(*),intent(in)::id
    integer a,key,value,k
    character(:),allocatable::method
    if(library)call fail('collections require program mode')
    a=lookup_var(id)
    if(is_dynamic(a))then
      call store_tensor_element(a);return
    end if
    if(v(a)%ty==0.and.axes(a)>0)then
      if(next()=='[')call fail('fixed array elements are read-only, initialize with dynamic(...) for indexed writes')
    end if
    if(.not.is_store(a))call fail('expected a collection')
    if(eat('['))then
      if(group(a)==3)call fail('set entries use add or discard')
      key=expr(1);call need(']');call need('=')
      if(group(a)==2)then
        if(v(key)%ty/=text_kind)call fail('dictionary keys must be str')
      else
        call require_index(key)
      end if
      value=store_value(a,expr(1))
      k=add(node(op='item',a=key,b=value))
      call event('put_item',a,k)
      return
    end if
    call need('.');method=ident();call need('(')
    if(method=='clear')then
      call need(')');call event('clear_store',a);return
    end if
    key=expr(1);call need(')')
    select case(method)
    case('append')
      if(group(a)/=1)call fail('append requires a list')
      value=store_value(a,key)
      call event('push_item',a,value)
    case('add')
      if(group(a)/=3.or.v(key)%ty/=text_kind)call fail('set.add requires a string key')
      call event('add_key',a,key)
    case('remove','discard')
      if(group(a)==1)then
        call require_index(key)
      else if(v(key)%ty/=text_kind)then
        call fail('expected a string key')
      end if
      call event(method,a,key)
    case('reserve')
      call require_index(key);call event('reserve',a,key)
    case default
      call fail('unknown collection method '//method)
    end select
  end subroutine
  recursive subroutine iteration_source(ids,source)
    integer,intent(out)::ids(3),source
    source=0
    if(keyword('range'))then
      call range_args(ids);return
    end if
    source=expr(1)
    if(is_store(source))then
      source=add(node(op='clone',a=source,prec=8,ty=v(source)%ty))
      ids(2)=add(node(op='length',a=source,ty=8,prec=8))
    else if(is_text(source))then
      ids(2)=add(node(op='text_len',a=source,ty=8,prec=8))
    else if(axes(source)==1.and.(is_dynamic(source).or.v(source)%ty==0))then
      if(library)call fail('vector iteration requires program mode')
      source=runtime_value(source,max(4,v(source)%prec))
      source=add(node(op='tensor_clone',a=source,ty=v(source)%ty,prec=v(source)%prec))
      ids(2)=add(node(op='tensor_dim',a=source,ty=8,prec=8))
      text_of(ids(2))%text='len'
    else
      call fail('for expects range, a collection, a vector or text')
    end if
    ids(1)=literal(0.0_real64,0);ids(3)=literal(1.0_real64,0)
  end subroutine
