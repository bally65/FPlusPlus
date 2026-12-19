  function c_symbol()result(id)
    character(:),allocatable::id
    integer i
    call need('=');id=quoted()
    if(len(id)<1.or.len(id)>255)call fail('external symbol must have 1 to 255 characters')
    if(index(letters,id(1:1))==0.or.verify(id,letters//digits)/=0)call fail('invalid external symbol',1401)
    do i=1,nproc
      if(procs(i)%foreign.or.procs(i)%exposed)then
        if(procs(i)%symbol==id)call fail('duplicate external symbol '//id)
      end if
    end do
  end function
  logical function c_scalar(ty)result(ok)
    integer,intent(in)::ty
    ok=(ty>=0.and.ty<=8).or.ty==ptr_kind
    if(ty<record_key.and.ty>tensor_key)ok=records(record_key-ty)%interop
  end function
  subroutine check_foreign(spec)
    type(procedure_spec),intent(in)::spec
    integer i,j,ty,h
    do i=0,spec%argc
      ty=spec%ty(i)
      if(c_scalar(ty))cycle
      if(spec%foreign.and.i==0.and.spec%like_arg>0.and.ty<=tensor_key)cycle
      if(ty==text_kind.and.(spec%foreign.or.i/=0))cycle
      if(spec%foreign.and.i>0)then
        if(ty==bytes_kind.or.ty<=tensor_key)cycle
        if(ty<record_key.and.ty>tensor_key)then
          h=record_key-ty
          if(records(h)%callable.and..not.records(h)%bound)then
            do j=0,ubound(records(h)%arg_ty,1)
              if(.not.c_scalar(records(h)%arg_ty(j)))call fail('C callbacks require interoperable arguments')
            end do
            cycle
          end if
        end if
      end if
      call fail('unsupported C boundary type '//language_type(ty,spec%prec(i)))
    end do
  end subroutine

  subroutine foreign_declaration(margin)
    integer,intent(in)::margin
    character(:),allocatable::action,id,name
    integer j,h
    if(library.or.session.or.margin/=0)call fail('C declarations require the top level of a compiled module')
    if(deny_unsafe)call fail("unsafe operation blocked by --deny-unsafe",1404)
    action=ident()
    uses_ffi=.true.
    select case(action)
    case('extern')
      if(ident()/='def')call fail('expected unsafe extern def')
      id=ident()
      if(resolve(id,owner(ln))/=0.or.space_id(id,owner(ln))/=0)call fail('duplicate function '//id)
      if(nf>=size(functions))call grow_functions()
      nf=nf+1;j=nf
      functions(j)%name=id;functions(j)%unit_id=owner(ln)
      call push_name(fn_names,id,owner(ln))
      functions(j)%spec%foreign=.true.
      call signature(j)
      if(.not.functions(j)%typed.or.functions(j)%nvars/=0)call fail('C declarations require a concrete typed signature')
      if(functions(j)%spec%ty(0)<=tensor_key)then
        if(.not.keyword("like"))call fail('a native tensor result needs like PARAMETER',1402)
        name=ident()
        associate(params=>functions(j)%args,spec=>functions(j)%spec)
          h=findloc(params(:functions(j)%n),name,dim=1)
          if(h==0)call fail('unknown result shape parameter '//name,1402)
          if(spec%ty(h)/=spec%ty(0).or.spec%prec(h)/=spec%prec(0)) &
            call fail('native result and shape parameter must have matching rank and precision',1402)
          spec%like_arg=h
        end associate
      end if
      name=c_symbol()
      call append_procedure(functions(j)%spec,h)
      functions(j)%native=h
      procs(h)%fn_id=j;procs(h)%header=ln;procs(h)%argc=functions(j)%n
      procs(h)%name=id;procs(h)%symbol=name
      call check_foreign(procs(h))
    case('export')
      id=qualified_ident()
      j=resolve(id,owner(ln))
      if(j==0)call fail('unknown exported function '//id)
      h=functions(j)%native
      if(h==0.or..not.functions(j)%typed)call fail('only a concrete typed function may be exported')
      if(procs(h)%foreign.or.procs(h)%exposed)call fail('function already bound to C')
      name=c_symbol()
      procs(h)%symbol=name;procs(h)%exposed=.true.
      call check_foreign(procs(h))
    case default
      call fail('expected extern or export after unsafe')
    end select
  end subroutine
