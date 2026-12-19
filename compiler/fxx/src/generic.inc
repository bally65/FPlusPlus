  ! A generic parameter appears in at least one input. Its concrete type,
  ! element precision and rank are part of the per-declaration cache key.
  integer function generic_id(j,word)result(k)
    integer,intent(in)::j
    character(*),intent(in)::word
    do k=1,functions(j)%nvars
      if(functions(j)%vars(k)%name==word)return
    end do
    k=0
  end function

  subroutine generic_variables(j,maxvar)
    integer,intent(in)::j,maxvar
    character(:),allocatable::word,contract
    integer id,c,h,rec
    if(.not.eat('['))return
    allocate(functions(j)%vars(maxvar))
    do
      word=ident()
      if(generic_id(j,word)>0)call fail('duplicate type parameter '//word)
      if(int_width(word)>0.or.resolve(word,owner(ln))>0)call fail('type parameter shadows a type or function '//word)
      select case(word)
      case('str','bytes','f32','f64','tensor','list','dict','set','fn')
        call fail('reserved type name '//word)
      end select
      id=functions(j)%nvars+1
      if(id>maxvar)call fail('too many type parameters (FPP_MAX_PARAMS='//str(max_params)//')')
      functions(j)%nvars=id
      functions(j)%vars(id)%name=word
      c=0
      if(eat(':'))then
        contract=qualified_ident()
        select case(contract)
        case('Any'); c=0
        case('Number'); c=-1
        case('Integer'); c=-2
        case('Real'); c=-3
        case('Text'); c=-4
        case default
          h=resolve(contract,owner(ln))
          if(h==0)call fail('unknown interface '//contract)
          rec=functions(h)%record_id
          if(rec==0)call fail('expected interface '//contract)
          if(.not.records(rec)%contract)call fail('expected interface '//contract)
          c=rec
        end select
      end if
      functions(j)%vars(id)%contract=c
      if(eat(']'))exit
      call need(',')
    end do
  end subroutine

  subroutine signature_type(j,m)
    integer,intent(in)::j,m
    integer saved,k,wrapper,q,r
    character(:),allocatable::word,name
    if(functions(j)%nvars>0)then
      saved=idx;word=ident();wrapper=0
      k=generic_id(j,word)
      if(k==0.and.(word=='tensor'.or.word=='list'))then
        call need('[');name=ident();k=generic_id(j,name)
        if(k>0)then
          if(word=='tensor')then
            call need(',');call ws();q=number();r=whole(q,.false.)
            if(r>max_rank)call fail('rank exceeds FPP_MAX_RANK')
            wrapper=r;uses_tensor=.true.
          else
            wrapper=-1
          end if
          call need(']')
        end if
      end if
      if(k>0)then
        functions(j)%var_at(m)=k
        functions(j)%wrapper(m)=wrapper
        return
      end if
      idx=saved
    end if
    call read_type(functions(j)%spec%ty(m),functions(j)%spec%prec(m))
  end subroutine

  subroutine satisfies(contract,ty,p)
    integer,intent(in)::contract,ty,p
    integer i,k,row
    character(:),allocatable::field
    select case(contract)
    case(0)
      return
    case(-1)
      if(ty<0)call fail('expected a Number')
    case(-2)
      if(ty<=0)call fail('expected an Integer')
    case(-3)
      if(ty/=0)call fail('expected a Real')
    case(-4)
      if(ty/=text_kind.and.ty/=bytes_kind)call fail('expected Text')
    case(1:)
      if(ty>=record_key.or.ty<=tensor_key)call fail('expected a struct satisfying '//trim(records(contract)%name))
      row=record_key-ty
      if(records(row)%enumeration)call fail('expected a struct for this interface')
      do i=1,records(contract)%n
        field=trim(records(contract)%fields(i))
        k=member_number(row,field)
        if(records(row)%ty(k)/=records(contract)%ty(i).or.records(row)%prec(k)/=records(contract)%prec(i)) &
          call fail('interface field type mismatch: '//field)
      end do
    end select
    if(p/=4.and.p/=8)call fail('invalid element precision')
  end subroutine

  subroutine actual_type(a,wrapper,ty,p)
    integer,intent(in)::a,wrapper
    integer,intent(out)::ty,p
    integer e
    ty=v(a)%ty;p=v(a)%prec
    if(wrapper>0)then
      if(axes(a)/=wrapper.or.(ty/=0.and..not.is_dynamic(a)))call fail('generic tensor rank or element mismatch')
      ty=0
    else if(wrapper<0)then
      if(.not.is_store(a).or.group(a)/=1)call fail('expected a generic list')
      e=element(a);ty=elem_type(e);p=elem_prec(e)
    else if(axes(a)>0.and..not.is_dynamic(a))then
      if(ty/=0)call fail('generic tensor requires a real element type')
      ty=tensor_type(axes(a),p)
    end if
    if(ty==0.and.p==0)then
      ty=8;p=8
    end if
  end subroutine

  subroutine instantiate(j,args,id,probe)
    integer,intent(in)::j,args(:)
    integer,intent(out)::id
    logical,intent(in)::probe
    integer t(functions(j)%nvars),p(functions(j)%nvars)
    logical known(functions(j)%nvars)
    integer h,m,k,ty,bits,wrap,e
    type(procedure_spec) s
    known=.false.
    associate(f=>functions(j))
      s=f%spec
      if(probe)then
        do k=1,f%nvars
          t(k)=0;p(k)=8
          select case(f%vars(k)%contract)
          case(-2);t(k)=8
          case(-4);t(k)=text_kind
          case(1:);t(k)=record_key-f%vars(k)%contract
          end select
        end do
      else
        do m=1,f%n
          k=f%var_at(m)
          if(k==0)cycle
          call actual_type(args(m),f%wrapper(m),ty,bits)
          call satisfies(f%vars(k)%contract,ty,bits)
          if(known(k))then
            if(t(k)/=ty.or.p(k)/=bits)call fail('conflicting types for '//trim(f%vars(k)%name),1202)
          end if
          known(k)=.true.;t(k)=ty;p(k)=bits
        end do
      end if
      do m=0,f%n
        k=f%var_at(m)
        if(k==0)cycle
        wrap=f%wrapper(m);ty=t(k)
        if(wrap>0)then
          if(ty/=0)call fail('tensor type parameter requires a real element')
          ty=tensor_type(wrap,p(k))
        else if(wrap<0)then
          e=findloc(elem_type==ty.and.elem_prec==p(k),.true.,dim=1)
          if(e==0)call fail('unsupported generic list element')
          ty=store_code(1,e)
        end if
        s%ty(m)=ty;s%prec(m)=p(k)
      end do
      do h=1,nproc
        if(procs(h)%fn_id/=j)cycle
        if(all(procs(h)%ty(:f%n)==s%ty(:f%n)).and.all(procs(h)%prec(:f%n)==s%prec(:f%n)))then
          id=h;return
        end if
      end do
      if(f%instances>=max_specializations)call fail('generic instance limit (FPP_MAX_SPECIALIZATIONS='// &
        str(max_specializations)//')')
      f%instances=f%instances+1
      s%fn_id=j;s%header=f%header;s%name=f%name;s%argc=f%n
      call append_procedure(s,id)
    end associate
  end subroutine

  subroutine append_procedure(s,id)
    type(procedure_spec),intent(in)::s
    integer,intent(out)::id
    type(procedure_spec),allocatable::temp(:)
    integer rc
    if(nproc==size(procs))then
      allocate(temp(2*nproc),stat=rc)
      if(rc/=0)call fail('unable to grow procedure table')
      temp(:nproc)=procs;call move_alloc(temp,procs)
    end if
    nproc=nproc+1
    id=nproc
    procs(id)=s
  end subroutine
