  recursive subroutine read_type(ty,p)
    integer,intent(out)::ty,p
    integer j
    character(:),allocatable::id
    id=qualified_ident();ty=int_width(id);p=8
    if(ty>0)return
    select case(id)
    case('list','dict','set');ty=collection_type(id)
    case('tensor');ty=read_tensor_type(p);uses_tensor=.true.
    case('fn','closure');ty=read_callable(id=='closure')
    case('Result');ty=read_result()
    case('ptr')
      if(session.or.library)call fail('pointers require compiled program mode')
      uses_ffi=.true.;ty=ptr_kind
    case('str');ty=text_kind
    case('bytes');ty=bytes_kind
    case('f32')
      p=4
    case('f64')
      p=8
    case default
      j=resolve(id,owner(ln))
      if(j==0)call fail('unknown type '//id)
      if(functions(j)%record_id==0)call fail('not a type '//id)
      if(records(functions(j)%record_id)%contract)call fail('use interface as a generic constraint')
      ty=record_key-functions(j)%record_id
    end select
  end subroutine
  logical function self_call(line_text,id)result(found)
    character(*),intent(in)::line_text,id
    integer i,start,n
    character quote,ch
    quote=' ';found=.false.;i=1;n=len(line_text)
    do while(i<=n)
      ch=line_text(i:i)
      if(quote/=' ')then
        if(ch==quote)quote=' '
        i=i+1
      else if(ch=="'".or.ch=='"')then
        quote=ch;i=i+1
      else if(index(letters,ch)>0)then
        start=i
        do while(i<=n)
          if(index(letters//digits,line_text(i:i))==0)exit
          i=i+1
        end do
        if(line_text(start:i-1)/=id)cycle
        do while(i<=n)
          if(line_text(i:i)/=' ')exit
          i=i+1
        end do
        found=line_text(i:i)=='(';return
      else
        i=i+1
      end if
    end do
  end function
  subroutine signature(j)
    integer,intent(in)::j
    integer n,count_typed,i,nslots,rc
    ! Every parameter after the first requires a comma. A tensor or dictionary
    ! type may contain additional commas. Use this inexpensive upper bound
    ! instead of reserving the maximum budget for every source declaration.
    nslots=1
    do i=idx,len(line(ln)%text)
      if(line(ln)%text(i:i)==',')nslots=nslots+1
      if(nslots>=max_params)exit
    end do
    nslots=min(max_params,nslots)
    associate(f=>functions(j))
      allocate(f%args(nslots),f%spec%ty(0:nslots),f%spec%prec(0:nslots),f%spec%params(nslots),stat=rc)
      if(rc/=0)call fail('unable to allocate function signature')
      f%args='';f%spec%ty=0;f%spec%prec=8;f%spec%params=0
    end associate
    call generic_variables(j,nslots)
    if(functions(j)%nvars>0)then
      allocate(functions(j)%var_at(0:nslots),functions(j)%wrapper(0:nslots))
      functions(j)%var_at=0;functions(j)%wrapper=0
    end if
    count_typed=0
    call need('(')
    if(.not.eat(')'))then
      do
        n=functions(j)%n+1
        if(n>size(functions(j)%args))call fail('too many parameters (FPP_MAX_PARAMS='//str(max_params)//')')
        functions(j)%args(n)=ident()
        if(any(functions(j)%args(:n-1)==functions(j)%args(n)))call fail('duplicate parameter')
        functions(j)%n=n
        if(eat(':'))then
          call signature_type(j,n)
          count_typed=count_typed+1
        end if
        if(eat(')'))exit
        call need(',')
      end do
    end if
    if(eat('-'))then
      call need('>')
      if(functions(j)%spec%foreign)then
        if(keyword('void'))then
          functions(j)%spec%sub=.true.;functions(j)%spec%ty(0)=4
        else
          call signature_type(j,0)
        end if
      else
        call signature_type(j,0)
      end if
      if(count_typed/=functions(j)%n)call fail('annotate every parameter of a typed function')
      functions(j)%typed=.true.
    else if(count_typed/=0.or.functions(j)%nvars>0)then
      call fail('expected -> and a return type')
    end if
    do i=1,functions(j)%nvars
      if(.not.any(functions(j)%var_at(1:functions(j)%n)==i))call fail('cannot infer '//trim(functions(j)%vars(i)%name))
    end do
  end subroutine
  subroutine register_procedure(j,at)
    integer,intent(in)::j,at
    integer i,h
    logical self,base,found
    character(:),allocatable::s
    self=.false.;base=.false.
    do i=functions(j)%first,functions(j)%last
      if(indent(i)<0)cycle
      s=adjustl(line(i)%text)
      found=self_call(s,functions(j)%name)
      if(found)self=.true.
      if(.not.found.and.(index(s,'return ')==1.or.index(s,'return(')==1))base=.true.
    end do
    if(self.and..not.base)call fail('recursive function requires a base return')
    functions(j)%header=at
    if(.not.self.and..not.functions(j)%typed)return
    if(functions(j)%nvars>0)return
    call append_procedure(functions(j)%spec,h)
    functions(j)%native=h
    procs(h)%fn_id=j;procs(h)%header=at;procs(h)%argc=functions(j)%n
    procs(h)%name=functions(j)%name
  end subroutine
  integer function typed_value(a,ty,p)result(k)
    integer,intent(in)::a,ty,p
    if(ty<=tensor_key)then
      if(axes(a)/=(tensor_key-ty)/2.or.v(a)%prec/=p)call fail('tensor argument rank or precision',1203)
      k=runtime_value(a,p)
      return
    end if
    if(axes(a)>0)call fail('typed function requires a scalar value')
    call fit_scalar(a,ty)
    k=a
    if(ty>0)then
      if(v(a)%ty==0)k=int_literal(int(v(a)%x,int64),ty)
    else if(v(a)%prec/=p)then
      if(v(a)%op=='const'.and.v(a)%prec==0)then
        k=literal(v(a)%x,p)
      else if(p==8)then
        k=add(node(op='f64',a=a,prec=8))
      else
        k=add(node(op='f32',a=a,prec=4))
      end if
    end if
  end function
  integer function native_call(id,args)result(k)
    integer,intent(in)::id,args(:)
    integer a,b,i
    if(library)call fail('out-of-line calls require program mode')
    a=0
    associate(spec=>procs(id))
      do i=1,spec%argc
        b=typed_value(args(i),spec%ty(i),spec%prec(i))
        a=add(node(op='item',a=a,b=b))
      end do
      k=add(node(op='call',a=a,ty=spec%ty(0),prec=spec%prec(0)))
      aux(k)=id
    end associate
  end function
  subroutine compile_procedures()
    integer i,j,k,slot,ret,h,next_template
    type(procedure_spec) spec
    main_end=nn
    if(library)return
    i=1;next_template=1
    do
      if(i>nproc)then
        if(.not.checking)exit
        do while(next_template<=nf)
          j=next_template;next_template=next_template+1
          if(functions(j)%nvars==0.or.functions(j)%instances/=0)cycle
          call instantiate(j,[integer::],h,.true.)
          exit
        end do
        if(i>nproc)exit
      end if
      ! Parsing the body can enqueue more specializations and move procs.
      ! Hold a value copy until the procedure is fully lowered.
      spec=procs(i)
        j=spec%fn_id;ln=spec%header;idx=1
        call rewind_locals(0)
        scope=0;nb=0;globals=0;level=1
        spec%first=nn+1
        do k=1,spec%argc
          slot=add(node(op='formal',prec=spec%prec(k),ty=spec%ty(k)))
          spec%params(k)=slot
          if(is_dynamic(slot))slot=add(node(op='tensor_clone',a=slot,ty=v(slot)%ty,prec=v(slot)%prec))
          if(is_store(slot))slot=add(node(op='clone',a=slot,prec=8,ty=v(slot)%ty))
          call assign(trim(functions(j)%args(k)),slot)
        end do
        slot=add(node(op='nresult',prec=spec%prec(0),ty=spec%ty(0)))
        spec%retval=slot;return_slot(level)=slot
        if(.not.spec%foreign)then
          call block_parse(functions(j)%first,functions(j)%last,4,ret)
          if(ret==0)call fail('missing return in '//trim(spec%name))
        end if
        spec%last=nn;return_slot(level)=0;level=0
      procs(i)=spec;i=i+1
    end do
  end subroutine
