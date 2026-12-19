  ! Range arguments are evaluated once before binding loop state. A library
  ! kernel still requires known endpoints to preserve the static kernel ABI.
  recursive subroutine range_args(args)
    integer,intent(out)::args(3)
    integer parts(3),n
    call need('(')
    n=0;parts=0
    do
      if(n==3)call fail('too many arguments to range')
      n=n+1;parts(n)=expr(1)
      if(v(parts(n))%ty<0)call fail('range requires integers')
      if(v(parts(n))%d(1)/=0)call fail('range requires scalar integers')
      if(v(parts(n))%op=='const'.and.v(parts(n))%prec/=0)call fail('range requires integers')
      if(eat(')'))exit
      call need(',')
    end do
    if(n==1)then
      args(1)=literal(0.0_real64,0);args(2)=parts(1)
    else
      args(:2)=parts(:2)
    end if
    args(3)=parts(3)
    if(n/=3)args(3)=literal(1.0_real64,0)
    if(v(args(3))%op=='const'.and.v(args(3))%x==0)call fail('zero step in range')
  end subroutine
  logical function has_transfer(first,last)
    integer,intent(in)::first,last
    integer j
    character(:),allocatable::s
    has_transfer=.true.
    do j=first,last
      s=trim(adjustl(line(j)%text))
      if(s=='break'.or.s=='continue'.or.index(s,'return ')==1.or.index(s,'return(')==1)return
    end do
    has_transfer=.false.
  end function
  logical function has_loop_return(first,last)
    integer,intent(in)::first,last
    integer j,i
    character(:),allocatable::s
    has_loop_return=.false.
    do j=first,last
      s=trim(adjustl(line(j)%text))
      if(index(s,'while ')/=1.and.index(s,'while(')/=1.and.index(s,'for ')/=1)cycle
      do i=j+1,last
        if(indent(i)<0)cycle
        if(indent(i)<=indent(j))exit
        s=trim(adjustl(line(i)%text))
        if(index(s,'return ')==1.or.index(s,'return(')==1)then
          has_loop_return=.true.;return
        end if
      end do
    end do
  end function
  subroutine begin_loop(first,last,iterator,index_name)
    integer,intent(in)::first,last
    character(*),intent(in)::iterator
    character(*),intent(in),optional::index_name
    integer saved,saved_idx,j,h,k
    character(:),allocatable::var
    saved=ln;saved_idx=idx
    if(nloops>=size(loops))call fail('loop nesting limit')
    nloops=nloops+1
    associate(loop=>loops(nloops))
      loop%level=level;loop%base=nb;loop%start=0
      allocate(loop%carry(nb));loop%carry=0
      do j=first-2,last
        if(j==first-2)then
          if(.not.present(index_name))cycle
          if(index_name=='')cycle
          var=index_name
        else if(j==first-1)then
          if(iterator=='')cycle
          var=iterator
        else
          if(indent(j)<0)cycle
          ln=j;idx=1;var=ident()
          if(.not.eat('='))cycle
        end if
        do h=nb,scope+1,-1
          if(names(h)/=var.or.loop%carry(h)/=0)cycle
          k=binding(h)
          loop%carry(h)=add(node(op='carry',a=k,d=v(k)%d,ty=v(k)%ty,prec=max(4,merge(8,v(k)%prec,v(k)%prec==0))))
          binding(h)=loop%carry(h)
          exit
        end do
      end do
    end associate
    ln=saved;idx=saved_idx;flow=.true.
  end subroutine
  subroutine publish_state()
    ! A continue/break snapshots values at that exact statement, including
    ! assignments in the current branch. Store only after all reads complete.
    integer,allocatable::snapshot(:)
    integer j,k,q
    associate(loop=>loops(nloops))
      allocate(snapshot(loop%base),source=0)
      do j=scope+1,loop%base
        q=loop%carry(j)
        if(q==0)cycle
        k=binding(j)
        if(.not.same_shape(v(k)%d,v(q)%d))call fail('loop changes shape of '//trim(names(j)))
        if(v(q)%ty/=v(k)%ty)call fit_scalar(k,v(q)%ty)
        ! A call made in this iteration owns its result. All reads and
        ! ordinary snapshots precede the swaps. The loop ends or transfers
        ! immediately after publication. Loop-invariant inputs, carry slots,
        ! aliases and values from outer loops still require a copy.
        if(k>loop%start.and.is_dynamic(k).and.(v(k)%op=='call'.or.v(k)%op=='invoke_fn'))then
          if(.not.any(snapshot(:j-1)==k))then
            snapshot(j)=k
            cycle
          end if
        end if
        snapshot(j)=add(node(op='copy',a=k,d=v(k)%d,prec=v(q)%prec,ty=v(q)%ty))
      end do
      do j=scope+1,loop%base
        if(loop%carry(j)/=0)call event('update',snapshot(j),loop%carry(j))
      end do
    end associate
  end subroutine
  subroutine transfer_loop(op)
    character(*),intent(in)::op
    if(nloops<1)call fail(op//' outside loop')
    if(loops(nloops)%level/=level)call fail(op//' outside loop')
    if(next()/=' ')call fail('unexpected text after '//op)
    call publish_state()
    call event(op,0,extra=loops(nloops)%start)
  end subroutine
  subroutine end_loop()
    integer j
    call publish_state()
    associate(loop=>loops(nloops))
      call event('loopend',0,extra=loop%start)
      call rewind_locals(loop%base)
      nb=loop%base
      do j=scope+1,nb
        if(loop%carry(j)>0)binding(j)=loop%carry(j)
      end do
      deallocate(loop%carry)
    end associate
    nloops=nloops-1
  end subroutine
  recursive subroutine for_loop(name,args,first,last,margin,ret,source,index_name,integer_loop)
    character(*),intent(in)::name,index_name
    logical,intent(in)::integer_loop
    integer,intent(in)::args(3),first,last,margin,source
    integer,intent(out)::ret
    integer j,begin,iterator,body_ret,chain,index_id
    integer(int64) lo,hi,inc,it,count,delta
    logical fixed,expand
    fixed=.true.;ret=0;count=-1
    do j=1,3
      if(v(args(j))%op/='const'.or.v(args(j))%prec/=0)fixed=.false.
    end do
    if(fixed)then
      lo=int(v(args(1))%x,int64);hi=int(v(args(2))%x,int64);inc=int(v(args(3))%x,int64)
      delta=(hi-lo)*sign(1_int64,inc)
      count=max(0_int64,(delta+abs(inc)-1)/abs(inc))
    end if
    expand=fixed.and.count<=unroll_limit
    if(checking.and.count==0)expand=.false.
    if(library)then
      if(.not.fixed)call fail('kernel range requires compile-time integers')
      if(count>max(256,unroll_limit))call fail('kernel exceeds unrolled range limit')
      expand=.true.
    else if(expand)then
      if(has_transfer(first,last))expand=.false.
    end if
    if(expand)then
      do it=lo,hi-sign(1_int64,inc),inc
        call assign(name,literal(real(it,real64),0))
        call block_parse(first,last,margin+4,ret)
        if(ret/=0)return
      end do
    else
      if(library)call fail('runtime range requires program mode')
      ! An existing iterator keeps its old value for an empty range. A new
      ! name survives the loop only if non-emptiness is known statically.
      if(count>0)call assign(name,args(1))
      call begin_loop(first,last,name,index_name)
      call event('rangestart',args(1),args(2),extra=args(3))
      begin=views(nv);loops(nloops)%start=begin
      if(integer_loop)v(begin)%ty=8
      iterator=add(node(op='iterator',ty=merge(8,0,integer_loop),prec=8))
      aux(iterator)=begin
      if(source==0.and..not.integer_loop)text_of(iterator)%text=trim(name)
      if(index_name/='')then
        index_id=int_builtin('i64',[iterator,0],1)
        call assign(index_name,index_id)
      end if
      if(is_store(source))then
        iterator=store_read(source,iterator,group(source)/=1)
      else if(is_dynamic(source))then
        chain=items([iterator])
        iterator=add(node(op='tensor_at',a=source,b=chain,prec=v(source)%prec))
      else if(is_text(source))then
        iterator=add(node(op='text_at',a=source,b=iterator,ty=merge(8,text_kind,v(source)%ty==bytes_kind),prec=8))
      end if
      call assign(name,iterator)
      call block_parse(first,last,margin+4,body_ret)
      call end_loop()
    end if
    ln=last;idx=len(line(last)%text)+1
  end subroutine
  subroutine emit_return(k)
    integer,intent(in)::k
    integer slot,value
    slot=return_slot(level)
    if(v(slot)%op=='nresult')then
      value=typed_value(k,v(slot)%ty,v(slot)%prec)
      call event('setret',value,slot)
      return
    end if
    if(v(slot)%prec<0)then
      v(slot)%d=v(k)%d;v(slot)%n=v(k)%n;v(slot)%ty=v(k)%ty
    else
      v(slot)%ty=result_type(slot,k)
      if(.not.same_shape(v(slot)%d,v(k)%d))call fail('incompatible return shapes')
    end if
    v(slot)%prec=max(4,v(slot)%prec,v(k)%prec)
    call event('setret',k,slot,extra=slot)
  end subroutine
