  integer function result_record(ty,p)result(t)
    integer,intent(in)::ty,p
    integer i
    type(record_spec) spec
    do i=1,nrecords
      if(.not.records(i)%is_result)cycle
      if(records(i)%ty(3)==ty.and.records(i)%prec(3)==p)then
        t=record_key-i
        return
      end if
    end do
    spec%name='Result';spec%is_result=.true.;spec%n=3
    allocate(spec%fields(3),spec%ty(3),spec%prec(3))
    spec%fields=[character(8)::'ok','error','value']
    spec%ty=[4,text_kind,ty];spec%prec=[8,8,p]
    call append_record(spec)
    t=record_key-nrecords
  end function

  recursive integer function read_result()result(t)
    integer ty,p
    call need('[');call read_type(ty,p);call need(']')
    t=result_record(ty,p)
  end function

  logical function is_result_node(k)result(ok)
    integer,intent(in)::k
    ok=.false.
    if(k<1)return
    if(.not.is_record(k))return
    ok=records(record_key-v(k)%ty)%is_result
  end function

  integer function result_builtin(id,args,n)result(k)
    character(*),intent(in)::id
    integer,intent(in)::args(:),n
    integer slot,r,a,val
    slot=return_slot(level)
    if(.not.is_result_node(slot).or.level/=1)call fail(id//' requires a function returning Result')
    if(n/=1)call fail(id//' expects one argument')
    r=record_key-v(slot)%ty;a=args(1)
    select case(id)
    case('ok')
      val=typed_value(a,records(r)%ty(3),records(r)%prec(3))
      k=add(node(op='result_ok',a=val,ty=v(slot)%ty,prec=8))
    case('err')
      if(v(a)%ty/=text_kind)call fail('err expects a message string')
      k=add(node(op='result_err',a=a,ty=v(slot)%ty,prec=8))
    case('try')
      if(.not.is_result_node(a))call fail('try requires a Result')
      r=record_key-v(a)%ty
      k=add(node(op='try_value',a=a,b=slot,ty=records(r)%ty(3),prec=records(r)%prec(3)))
    end select
  end function

  recursive subroutine deferred_call(margin)
    integer,intent(in)::margin
    integer call_id,k,a,slot,snapshot,id,j,chain
    integer,allocatable::args(:)
    slot=return_slot(level)
    if(level/=1.or.margin/=4.or.slot==0)call fail('defer needs the outer block of a typed function')
    if(v(slot)%op/='nresult')call fail('defer requires a typed function')
    call_id=expr(1)
    if(v(call_id)%op/='call'.or.call_id/=nn)call fail('defer expects a direct typed function call')
    ! Evaluate arguments now, including snapshots of buffers that the function
    ! may still mutate. The pending call is emitted at each later return site.
    id=aux(call_id);k=v(call_id)%a
    allocate(args(procs(id)%argc))
    do j=size(args),1,-1
      a=v(k)%b;snapshot=a
      if(is_store(a).or.is_dynamic(a))snapshot=add(node(op='copy',a=a,ty=v(a)%ty,prec=v(a)%prec))
      args(j)=snapshot
      k=v(k)%a
    end do
    chain=items(args)
    v(call_id)%op='unused'
    k=add(node(op='deferred',a=chain,ty=v(call_id)%ty,prec=v(call_id)%prec))
    aux(k)=id
  end subroutine
