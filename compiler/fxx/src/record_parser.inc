  subroutine append_record(spec)
    type(record_spec),intent(in)::spec
    type(record_spec),allocatable::tmp(:)
    integer rc
    if(nrecords==size(records))then
      allocate(tmp(2*nrecords),stat=rc)
      if(rc/=0)call fail('unable to grow type table')
      tmp(:nrecords)=records;call move_alloc(tmp,records)
    end if
    nrecords=nrecords+1
    records(nrecords)=spec
  end subroutine
  ! Type constructors share the function namespace and use the same import
  ! visibility rules. Members are resolved before generating Fortran names.
  subroutine record_declaration(mode,at,last,margin)
    character(*),intent(in)::mode
    integer,intent(inout)::at
    integer,intent(in)::last,margin
    character(:),allocatable::name,field
    integer first,finish,i,m,rc
    if(margin/=0)call fail('type declarations must be top level')
    name=ident()
    if(resolve(name,owner(ln))/=0.or.space_id(name,owner(ln))/=0)call fail('duplicate type or function '//name)
    call bounds(at,last,margin,first,finish)
    block
      type(record_spec) spec
      m=min(max_fields,finish-first+1)
      allocate(spec%fields(m),spec%ty(m),spec%prec(m),stat=rc)
      if(rc/=0)call fail('unable to allocate record fields')
      spec%fields='';spec%ty=0;spec%prec=8
      spec%interop=mode=='cstruct'
      if(spec%interop)uses_ffi=.true.
      spec%name=name;spec%enumeration=mode=='enum';spec%contract=mode=='interface';m=0
      do i=first,finish
        if(indent(i)<0)cycle
        ln=i;idx=5
        if(indent(i)/=4)call fail('expected an indented field')
        field=ident()
        if(m>=size(spec%fields))call fail('too many fields in '//name//' (FPP_MAX_FIELDS='//str(max_fields)//')')
        if(any(spec%fields(:m)==field))call fail('duplicate member '//field)
        m=m+1;spec%fields(m)=field
        if(.not.spec%enumeration)then
          call need(':');call read_type(spec%ty(m),spec%prec(m))
          if(spec%interop.and..not.c_scalar(spec%ty(m)))call fail('cstruct needs interoperable fields',1402)
        end if
        if(next()/=' ')call fail('unexpected text in type declaration')
      end do
      if(m==0)call fail('empty type')
      spec%n=m
      call append_record(spec)
      if(nf>=size(functions))call grow_functions()
      nf=nf+1;functions(nf)%name=name;functions(nf)%unit_id=owner(at)
      call push_name(fn_names,name,owner(at))
      functions(nf)%record_id=nrecords;functions(nf)%n=m
    end block
    at=finish;ln=at;idx=len(line(at)%text)+1
  end subroutine
  integer function member_number(id,field,direct)result(k)
    integer,intent(in)::id
    character(*),intent(in)::field
    logical,optional,intent(in)::direct
    integer j
    character(:),allocatable :: message
    k=findloc(records(id)%fields(:records(id)%n),field,dim=1)
    if(k/=0)return
    ! For a parsed member, the cursor is just past the token. A generic
    ! constraint can request a different field without a source token.
    if(present(direct))then
      if(direct)idx=max(1,idx-len(field))
    end if
    message='no member '//field//' on '//trim(records(id)%name)//'. Available members include '
    do j=1,min(8,records(id)%n)
      if(j>1)message=message//', '
      message=message//trim(records(id)%fields(j))
    end do
    if(records(id)%n>8)message=message//', ...'
    call fail(message)
  end function
  integer function make_record(id,args)result(k)
    integer,intent(in)::id,args(:)
    integer i,a,b
    if(library)call fail('records require program mode')
    a=0
    associate(spec=>records(id))
      if(spec%contract)call fail('interface cannot be constructed')
      if(spec%enumeration)call fail('enum requires a named member')
      do i=1,spec%n
        b=typed_value(args(i),spec%ty(i),spec%prec(i))
        a=add(node(op='item',a=a,b=b))
      end do
      k=add(node(op='construct',a=a,ty=record_key-id,prec=8))
    end associate
  end function
  recursive integer function member_access(a,field)result(k)
    integer,intent(in)::a
    character(*),intent(in)::field
    integer id,j
    if(is_store(a).and.field=='get')then
      block
        integer key,default,pair,et
        if(group(a)/=2)call fail('get requires a dictionary')
        call need('(')
        key=expr(1)
        if(v(key)%ty/=text_kind)call fail('get key must be str')
        call need(',')
        default=expr(1)
        call need(')')
        default=store_value(a,default)
        pair=add(node(op='item',a=key,b=default))
        et=element(a)
        k=add(node(op='default_key',a=a,b=pair,ty=elem_type(et),prec=elem_prec(et)))
        return
      end block
    end if
    if(v(a)%ty==text_kind)then
      block
        integer :: args(2),other
        args=[a,0]
        call need('(')
        select case(field)
        case('split','strip','splitlines','startswith','endswith')
          if(eat(')'))then
            k=text_builtin(field,args,1)
          else
            args(2)=expr(1)
            call need(')')
            k=text_builtin(field,args,2)
          end if
        case('join')
          other=expr(1)
          call need(')')
          args=[other,a]
          k=store_builtin('join',args,2)
          if(k==0)call fail('join expects list[str]')
        case default
          call fail('unknown string method '//field)
        end select
        return
      end block
    end if
    if(.not.is_record(a))call fail('field access requires a struct')
    id=record_key-v(a)%ty
    if(records(id)%callable)call fail('function values have no accessible members')
    if(records(id)%enumeration)call fail('use the enum type to select a member')
    j=member_number(id,field,.true.)
    k=add(node(op='member',a=a,ty=records(id)%ty(j),prec=records(id)%prec(j)))
    aux(k)=j
  end function
