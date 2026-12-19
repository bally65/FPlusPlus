module parser
  use tree
  use iso_fortran_env,only:iostat_end,iostat_eor
  implicit none
  character(*),parameter::letters='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_',digits='0123456789'
  type parameter_spec
    character(symbol_width) :: name=''
    integer :: contract=0
  end type
  type fn
    integer::nvars=0,header=0,instances=0
    type(parameter_spec),allocatable::vars(:)
    integer,allocatable::var_at(:),wrapper(:)
    character(symbol_width)::name=''
    character(symbol_width),allocatable::args(:)
    integer::n=0,first=0,last=0,unit_id=1
    logical::busy=.false.,loop_return=.false.,typed=.false.,called=.false.
    integer::native=0,record_id=0
    type(procedure_spec)::spec
  end type
  type loop_scope
    integer::level=0,base=0,start=0
    integer,allocatable::carry(:)
  end type
  type(loop_scope)::loops(256)
  integer::nloops=0,return_slot(0:256)=0
  type(fn),allocatable::functions(:)
  type namespace
    character(symbol_width)::alias=''
    integer::file=0,owner=0
  end type
  type(namespace),allocatable :: namespaces(:)
  integer :: nlinks=0,nspace=0
  character(symbol_width),allocatable::linkname(:)
  integer,allocatable :: links(:),linkowner(:),modstate(:),modfirst(:),modlast(:)
  character(symbol_width),allocatable::modnames(:)
  integer::globals=0,nf=0,nb=0,scope=0,steps=0,level=0,depth=0
  character(symbol_width),allocatable::names(:)
  integer,allocatable::binding(:)
  type symbol_index
    integer::used=0
    integer,allocatable::heads(:),previous(:),codes(:)
  end type
  type(symbol_index)::fn_names,module_aliases,imported_names,local_names
contains
  include 'name_index.inc'
  include 'check_inline.inc'
  include 'symbols.inc'
  include 'unsafe_policy.inc'
  include 'borrow_check.inc'
  include 'modules.inc'
  include 'statements.inc'
  include 'loops.inc'
  include 'sections.inc'
  include 'tensor_parser.inc'
  include 'number_tokens.inc'
  include 'procedures.inc'
  include 'generic.inc'
  include 'callable.inc'
  include 'result.inc'
  include 'ffi_parser.inc'
  include 'text_parser.inc'
  include 'container_parser.inc'
  include 'record_parser.inc'
  include 'ieee_nodes.inc'
  include 'session_parser.inc'
  subroutine ws()
    do while(idx<=len_trim(line(ln)%text))
      if(line(ln)%text(idx:idx)/=' ')exit
      idx=idx+1
    end do
  end subroutine
  character function next()
    call ws()
    next=' '
    if(idx<=len(line(ln)%text))next=line(ln)%text(idx:idx)
  end function
  logical function eat(c)
    character,intent(in)::c
    eat=next()==c
    if(eat)idx=idx+1
  end function
  subroutine need(c)
    character,intent(in)::c
    if(.not.eat(c))call fail('expected '//c)
  end subroutine
  function ident()result(id)
    character(:),allocatable::id
    integer::start
    if(.not.name_start(next()))call fail('expected name')
    start=idx
    do while(idx<=len(line(ln)%text))
      if(.not.name_part(line(ln)%text(idx:idx)))exit
      idx=idx+1
    end do
    if(idx-start>max_identifier)call fail('identifier too long (FPP_MAX_IDENTIFIER='//str(max_identifier)//')')
    id=line(ln)%text(start:idx-1)
  end function
  subroutine assign(id,k)
    character(*),intent(in)::id
    integer,intent(in)::k
    integer j,val
    if(space_id(id,owner(ln))/=0)call fail('name reserved by module '//id)
    val=k
    if(is_dynamic(k))then
      if(any(binding(:nb)==k))val=add(node(op='tensor_clone',a=k,ty=v(k)%ty,prec=v(k)%prec))
    else if(is_store(k))then
      if(any(binding(:nb)==k))val=add(node(op='clone',a=k,ty=v(k)%ty,prec=8))
    end if
    j=bound_slot(id,.true.)
    if(j>0)then
      binding(j)=val;return
    end if
    if(nb>=size(names))call grow_bindings()
    nb=nb+1;names(nb)=id;binding(nb)=val
  end subroutine
  function number(as64)result(k)
    logical,optional,intent(in)::as64
    integer::k,start,p,rc,n
    real(real64)::x
    logical::point,expo
    character c
    start=idx;p=0;point=.false.;expo=.false.;n=0
    do while(idx<=len(line(ln)%text))
      c=line(ln)%text(idx:idx)
      if(index(digits,c)>0)then
        n=n+1
      else if(c=='.'.and..not.point.and..not.expo)then
        point=.true.;p=4
      else if(index('eE',c)>0.and..not.expo.and.n>0)then
        expo=.true.;p=4;n=0
        if(idx<len(line(ln)%text))then
          if(index('+-',line(ln)%text(idx+1:idx+1))>0)idx=idx+1
        end if
      else
        exit
      end if
      idx=idx+1
    end do
    if(n==0)call fail('malformed numeric literal')
    read(line(ln)%text(start:idx-1),*,iostat=rc)x
    if(rc/=0)call fail('invalid number')
    if(present(as64))then
      if(as64)p=8
    end if
    if(p==4.and.abs(x)>huge(1.0))call fail('FP32 literal overflow')
    k=literal(x,p)
  end function
  ! Explicit f64(<signed literal>) is parsed directly as binary64. In a
  ! compound expression only the final conversion is explicit, so do not
  ! silently promote intermediate FP32 operations.
  integer function direct_f64()result(k)
    integer old,p,sgn
    character c
    k=0;old=idx;sgn=1
    if(eat('-'))then
      sgn=-1
    else if(eat('+'))then
      sgn=1
    end if
    c=next()
    if(index(digits//'.',c)==0)then
      idx=old;return
    end if
    p=idx
    do while(p<=len(line(ln)%text))
      c=line(ln)%text(p:p)
      if(index('0123456789.eE',c)==0)then
        if(c/='+'.and.c/='-')exit
        if(index('eE',line(ln)%text(p-1:p-1))==0)exit
      end if
      p=p+1
    end do
    do while(p<=len(line(ln)%text))
      if(line(ln)%text(p:p)/=' ')exit
      p=p+1
    end do
    if(p<=len(line(ln)%text))then
      if(line(ln)%text(p:p)==')')then
        k=number(.true.)
        if(sgn<0)v(k)%x=-v(k)%x
        call need(')');return
      end if
    end if
    idx=old
  end function
  logical function keyword(key)
    character(*),intent(in)::key
    integer after
    call ws()
    keyword=.false.;after=idx+len(key)
    if(after>len(line(ln)%text)+1)return
    if(line(ln)%text(idx:after-1)/=key)return
    if(after<=len(line(ln)%text))then
      if(name_part(line(ln)%text(after:after)))return
    end if
    idx=after;keyword=.true.
  end function

  logical function named_argument(key)result(found)
    character(*),intent(in)::key
    integer saved
    saved=idx
    found=.false.
    if(keyword(key))then
      if(eat('='))then
        if(next()/='=')then
          found=.true.
          return
        end if
      end if
    end if
    idx=saved
  end function

  recursive integer function expr(minp,bp)result(k)
    integer,intent(in)::minp
    integer,optional,intent(in)::bp
    integer levelbp,zero,one,truth,lhs,op_column,after_rhs
    logical named_axis,named_lanes
    integer::a,b,j,m,pr,t,pwr,base,ca,cb
    integer,allocatable::args(:),sub(:)
    character::c
    character(:),allocatable::id
    depth=depth+1
    if(depth>max_nesting)call fail('expression nesting limit (FPP_MAX_NESTING='//str(max_nesting)//')')
    c=next()
    levelbp=1
    if(present(bp))levelbp=bp
    if(minp==1.and.levelbp<=3)then
      if(keyword('not'))then
        a=as_condition(expr(1,3))
        if(axes(a)>0)call fail('not expects a scalar')
        zero=literal(0.0_real64,0)
        k=add(node(op='cmp==',a=a,b=zero,prec=4))
        goto 140
      end if
    end if
    if(c=='"'.or.c=="'")then
      if(library)call fail('text requires program mode')
      k=add(node(op='text',ty=text_kind,prec=8));text_of(k)%text=quoted()
    else if(eat('('))then
      k=expr(1);call need(')')
    else if(eat('+'))then
      k=expr(3)
      if(v(k)%ty<0.and..not.is_dynamic(k))call fail('unary plus requires numbers')
    else if(eat('-'))then
      a=expr(3)
      if(v(a)%ty<0.and..not.is_dynamic(a))call fail('unary minus requires numbers')
      ! Preserve the parsed value for a later explicit f64 conversion.
      if(v(a)%op=='const')then
        k=literal(-v(a)%x,v(a)%prec)
      else
        k=binary('*',literal(-1.0_real64,0),a)
      end if
    else if(index(digits//'.',c)>0)then
      k=number()
    else if(eat('['))then
      m=0;a=0
      do
        b=expr(1);m=m+1
        if(v(b)%ty<0)call fail('tensor literals require numbers')
        if(m==1)sub=v(b)%d
        if(.not.same_shape(sub,v(b)%d))call fail('ragged list')
        if(m>1.and.v(a)%ty/=v(b)%ty)call fail('mixed list types, cast each item')
        a=add(node(op='item',a=a,b=b,prec=max(v(a)%prec,v(b)%prec,4),ty=v(b)%ty))
        if(eat(']'))exit
        call need(',')
      end do
      k=add(node(op='list',a=a,d=padded([m,sub(:count(sub>0))]),prec=v(a)%prec,ty=v(a)%ty))
    else
      id=qualified_ident()
      if((id=='list'.or.id=='dict'.or.id=='set').and.next()=='[')then
        if(library)call fail('collections require program mode')
        t=collection_type(id);call need('(');call need(')')
        k=add(node(op='new_store',ty=t,prec=8))
      else if(eat('('))then
        allocate(args(maxarg));args=0;m=0;named_axis=.false.;named_lanes=.false.
        if(int_width(id)>0.and.resolve(id,owner(ln))==0)then
          k=direct_integer(int_width(id))
          if(k/=0)goto 120
        end if
        if(id=='f64'.and.resolve(id,owner(ln))==0)then
          k=direct_f64()
          if(k/=0)goto 120
        end if
        ! An empty dimension tuple is distinct from no argument. Leave
        ! parenthesized expressions, user procedures and callable names alone.
        if(array_preview.and.(id=='zeros'.or.id=='ones'))then
          if(resolve(id,owner(ln))==0.and..not.callable_value(find_binding(id)))then
            base=idx
            if(eat('('))then
              if(eat(')'))then
                call need(')')
                k=add(node(op='tensor_init',ty=tensor_type(0,4),prec=4))
                text_of(k)%text=id
                goto 120
              end if
            end if
            idx=base
          end if
        end if
        if(id=='csv'.or.id=='csv64')then
          k=csv_node(id)
          goto 120
        end if
        if(.not.eat(')'))then
          do
            if(m>=maxarg)call fail('too many arguments, check FPP_MAX_PARAMS, FPP_MAX_FIELDS and FPP_MAX_RANK')
            m=m+1
            if(m==2)then
              if(array_preview.and.id=='reshape'.and.resolve(id,owner(ln))==0)then
                if(.not.callable_value(find_binding(id)))then
                  base=idx
                  if(eat('('))then
                    if(eat(')'))then
                      call need(')')
                      t=max(4,v(args(1))%prec)
                      a=runtime_value(args(1),t)
                      k=add(node(op='tensor_init',a=a,ty=tensor_type(0,t),prec=t))
                      text_of(k)%text=id
                      goto 120
                    end if
                  end if
                  idx=base
                end if
              end if
              named_axis=named_argument('axis')
              if(.not.named_axis)named_lanes=named_argument('lanes')
            end if
            if(named_axis.and.m==3)then
              if(.not.named_argument('keepdims'))call fail('expected keepdims=0 or keepdims=1')
            end if
            args(m)=expr(1)
            if(eat(')'))exit
            call need(',')
          end do
        end if
        j=resolve(id,owner(ln))
        a=find_binding(id)
        if(named_lanes)then
          if(j>0.or.callable_value(a))call fail('keyword lanes requires a builtin reduction')
          k=lane_reduction(id,args,m)
        else if(named_axis)then
          if(j>0.or.callable_value(a))call fail('keyword axis requires a builtin reduction')
          k=axis_reduction(id,args,m)
        else if(callable_value(a))then
          k=indirect_call(a,args,m)
        else if(j>0)then
          k=invoke(j,args,m)
        else if(m1_profile.and.any(id==[character(12)::'fp_probe','fp_bits','fp_from_bits','fma']))then
          k=ieee_node(id,args,m)
        else if(id=='ok'.or.id=='err'.or.id=='try')then
          k=result_builtin(id,args,m)
        else if(id=='bind')then
          if(m/=2.or.v(args(1))%op/='fnvalue')call fail('bind expects a typed function name and environment')
          if(v(args(1))%a/=0)call fail('function is already bound')
          k=function_value(aux(args(1)),args(2))
        else if(id=='apply')then
          if(m<1)call fail('apply expects a function value')
          k=indirect_call(args(1),args(2:),m-1)
        else if(id=='int_arg')then
          if(library)call fail('runtime arguments unavailable in library')
          if(m<1.or.m>2)call fail('expected int_arg(index[, default])')
          t=whole(args(1),.false.)
          if(m==2)then
            if(v(args(2))%d(1)>0)call fail('default must be scalar')
            call fit_scalar(args(2),8)
          end if
          k=add(node(op='int_arg',a=args(2),ty=8,prec=8,x=real(t,real64)))
        else if(id=='arg'.or.id=='argc')then
          if(library)call fail('runtime arguments unavailable in library')
          if(id=='argc')then
            if(m/=0)call fail('argc takes no arguments')
            k=add(node(op='argc',prec=8))
          else
            if(m<1.or.m>2)call fail('expected arg(index[, default])')
            t=whole(args(1),.false.)
            if(v(args(2))%d(1)>0.or.v(args(2))%ty/=0)call fail('default must be a numeric scalar')
            k=add(node(op='arg',a=args(2),prec=8,x=real(t,real64)))
          end if
        else
          k=builtin(id,args,m)
        end if
      else
        j=resolve(id,owner(ln))
        if(j>0)then
          t=functions(j)%record_id
          if(t==0.and.find_binding(id)==0)then
            if(.not.functions(j)%typed)call fail('function values require a typed declaration')
            k=function_value(functions(j)%native,0)
            goto 120
          end if
          if(t/=0)then
            if(records(t)%enumeration)then
              call need('.')
              b=member_number(t,ident(),.true.)
              k=add(node(op='enum',ty=record_key-t,prec=8,ival=int(b-1,int64)))
              goto 120
            end if
          end if
        end if
        k=lookup_var(id)
      end if
    end if
120 do
      if(eat('.'))then
        k=member_access(k,ident())
        cycle
      end if
      if(callable_value(k).and.next()=='(')then
        call need('(')
        if(.not.allocated(args))allocate(args(maxarg))
        m=0;args=0
        if(.not.eat(')'))then
          do
            if(m>=max_params)call fail('too many function arguments (FPP_MAX_PARAMS)')
            m=m+1;args(m)=expr(1)
            if(eat(')'))exit
            call need(',')
          end do
        end if
        k=indirect_call(k,args,m)
        cycle
      end if
      if(.not.eat('['))exit
      if(is_dynamic(k))then
        k=runtime_section(k)
      else if(is_store(k))then
        a=expr(1);call need(']')
        k=store_read(k,a,.false.)
      else if(is_text(k))then
        k=text_index(k)
      else if(array_preview.and.v(k)%ty==0.and.axes(k)>0)then
        ! Fixed real arrays may produce empty slices. A descriptor keeps
        ! rank separate from padding and retains the element precision.
        k=runtime_value(k,max(4,v(k)%prec))
        k=runtime_section(k)
      else
        k=section_node(k)
      end if
    end do
    c=next()
    if(c=='*'.and.idx<len(line(ln)%text))then
      if(line(ln)%text(idx:idx+1)=='**')then
        op_column=idx;idx=idx+2
        b=expr(3);after_rhs=idx;idx=op_column
        pwr=whole(b,.false.)
        if(pwr>max_power)call fail('power must be between 1 and FPP_MAX_POWER='//str(max_power))
        if(v(k)%ty<0.and..not.is_dynamic(k))call fail('power requires numbers')
        base=k
        do j=2,pwr
          k=binary('*',k,base)
        end do
        idx=after_rhs
      end if
    end if
    do
      c=next()
      if(index('+-*/@%',c)==0)exit
      pr=merge(1,2,index('+-',c)>0)
      if(pr<minp)exit
      op_column=idx;id=c;idx=idx+1
      if(c=='/'.and.idx<=len(line(ln)%text))then
        if(line(ln)%text(idx:idx)=='/')then
          idx=idx+1;id='//'
        end if
      end if
      b=expr(pr+1);after_rhs=idx;idx=op_column
      if(c=='@')then
        k=mat_node(k,b)
      else
        k=binary(id,k,b)
      end if
      idx=after_rhs
    end do
    if(minp==1.and.levelbp<=3)then
      c=next()
      if(index('=<>!',c)>0)then
        op_column=idx;id=c;idx=idx+1
        if(idx<=len(line(ln)%text))then
          if(line(ln)%text(idx:idx)=='=')then
            id=id//'=';idx=idx+1
          end if
        end if
        if(id=='='.or.id=='!')call fail('expected == or !=')
        b=expr(1,4);after_rhs=idx;idx=op_column
        if(v(k)%ty==ptr_kind.or.v(b)%ty==ptr_kind)call fail('test a pointer with is_null')
        if(is_store(k).or.is_store(b))call fail('collections cannot be compared directly')
        if(is_record(k))then
          if(.not.records(record_key-v(k)%ty)%enumeration)call fail('compare struct fields individually')
          if(id/='=='.and.id/='!=')call fail('enums support equality and inequality')
        end if
        if(id=='!=')id='/='
        if(is_dynamic(k).or.is_dynamic(b))then
          k=runtime_binary('cmp'//id,k,b)
        else
          j=result_type(k,b)
          call broadcast_pair(k,b,ca,cb,sub)
          if(is_text(k))then
            k=add(node(op='text_cmp',a=ca,b=cb,prec=4));text_of(k)%text=id
          else
            k=add(node(op='cmp'//id,a=ca,b=cb,prec=max(4,v(ca)%prec,v(cb)%prec),d=sub))
          end if
        end if
        idx=after_rhs
      end if
    end if
140 if(minp==1.and.levelbp<=2)then
      do
        if(keyword('and'))then
          pr=2
        else if(levelbp==1)then
          if(.not.keyword('or'))exit
          pr=1
        else
          exit
        end if
        if(library)call fail('boolean control requires program mode')
        lhs=as_condition(k)
        if(axes(lhs)>0)call fail('boolean operand must be scalar')
        flow=.true.
        call event('branch',lhs)
        if(pr==1)call event('otherwise',0)
        b=as_condition(expr(1,pr+1))
        if(axes(b)>0)call fail('boolean operand must be scalar')
        zero=literal(0.0_real64,0);one=literal(1.0_real64,0)
        truth=add(node(op='cmp/=',a=b,b=zero,prec=4))
        call event('endbranch',0)
        if(pr==2)then
          k=merged(lhs,truth,zero)
        else
          k=merged(lhs,one,truth)
        end if
      end do
    end if
    depth=depth-1
  end function
  recursive function invoke(j,args,m)result(k)
    integer,intent(in)::j,args(:),m
    integer::k,save_ln,save_idx,base,oldscope,i
    if(m/=functions(j)%n)call fail('wrong argument count')
    if(functions(j)%record_id/=0)then
      k=make_record(functions(j)%record_id,args);return
    end if
    if(functions(j)%nvars/=0)then
      call instantiate(j,args,i,.false.)
      k=native_call(i,args);return
    end if
    if(functions(j)%native/=0)then
      k=native_call(functions(j)%native,args);return
    end if
    if(functions(j)%busy)call fail('recursive function')
    functions(j)%called=.true.
    save_ln=ln;save_idx=idx;base=nb;oldscope=scope;scope=nb
    functions(j)%busy=.true.
    do i=1,m
      call assign(functions(j)%args(i),args(i))
    end do
    if(level==0)globals=base
    if(level>=max_nesting)call fail('function nesting limit (FPP_MAX_NESTING='//str(max_nesting)//')')
    level=level+1;return_slot(level)=0
    if(functions(j)%loop_return.and..not.library)then
      flow=.true.
      return_slot(level)=add(node(op='result',prec=-1))
      call event('body',0,extra=return_slot(level))
    end if
    call block_parse(functions(j)%first,functions(j)%last,4,k)
    if(k==0)call fail('missing return')
    if(return_slot(level)/=0)then
      k=return_slot(level)
      call event('endbody',0,extra=k)
    end if
    level=level-1
    functions(j)%busy=.false.
    call rewind_locals(base)
    nb=base;scope=oldscope;ln=save_ln;idx=save_idx
  end function
  integer function indent(j)
    integer,intent(in)::j
    indent=verify(line(j)%text,' ')-1
  end function
  recursive subroutine block_parse(first,last,margin,ret)
    integer,intent(in) :: first,last,margin
    integer,intent(out) :: ret
    integer start,k
    start=nn+1
    call parse_block_body(first,last,margin,ret)
    if(.not.m1_profile.or.level/=1.or.margin<=4)return
    ! A lexical defer runs once at fall-through. The closing event also
    ! bounds the interval in which a nonlocal exit must invoke it.
    do k=nn,start,-1
      if(v(k)%op/='deferred'.or.v(k)%cleanup_end/=0)cycle
      call event('cleanup',k)
      v(k)%cleanup_end=nn
    end do
  end subroutine

  recursive subroutine parse_block_body(first,last,margin,ret)
    integer,intent(in)::first,last,margin
    integer,intent(out)::ret
    integer::i,k,beg,finish,range_ids(3),source,returned,j_range
    logical :: integer_loop
    character(:),allocatable::id,name,index_name
    if(margin/4>max_nesting)call fail('too many nested blocks (FPP_MAX_NESTING='//str(max_nesting)//')')
    ret=0;returned=0;i=first
    do while(i<=last)
      ln=i;idx=margin+1
      if(indent(i)<0)then
        i=i+1;cycle
      end if
      steps=steps+1
      if(steps>max_steps)call fail('expansion limit (FPP_MAX_STEPS='//str(max_steps)//')')
      if(indent(i)/=margin)call fail('expected '//str(margin)//' spaces')
      id=ident()
      if((owner(i)>1.or.export_module).and.margin==0)then
        if(.not.any(id==[character(9)::'from','def','enum','struct','import','interface','unsafe','cstruct'])) &
          call fail('module has top-level statements')
      end if
      if(watchpoints.or.profiling)then
        select case(id)
        case('unsafe','struct','enum','interface','cstruct','from','import','def')
          continue
        case default
          call add_sourcepoint()
        end select
      end if
      select case(id)
      case('unsafe')
        call foreign_declaration(margin)
      case('struct','enum','interface','cstruct')
        call record_declaration(id,i,last,margin)
      case('from','import')
        if(margin/=0)call fail('imports must be top level')
        call import_line(id=='import')
      case('defer')
        call deferred_call(margin)
      case('break','continue')
        call transfer_loop(id)
      case('if','while')
        if(library)call fail('control flow requires program mode')
        call control(id,i,last,margin,ret)
      case('assert')
        if(library)call fail('assert requires program mode')
        k=as_condition(expr(1))
        call event('assertion',k)
      case('write_text','write_bytes')
        if(library)call fail('file I/O requires program mode')
        call write_file(id)
      case('save_csv')
        if(library)call fail('save_csv requires program mode')
        call need('(');call save_node()
      case('def','for')
        name=ident()
        if(id=='def')then
          if(margin/=0)call fail('invalid function definition')
          if(nf>=size(functions))call grow_functions()
          if(resolve(name,owner(i))/=0.or.space_id(name,owner(i))/=0)call fail('duplicate function')
          nf=nf+1;functions(nf)%name=name;functions(nf)%unit_id=owner(i)
          call push_name(fn_names,name,owner(i))
          call signature(nf)
        else
          index_name=''
          integer_loop=eat(':')
          if(integer_loop)then
            if(library)call fail('typed range requires program mode')
            if(ident()/='i64')call fail('typed range expects i64')
          else if(eat(','))then
            index_name=name
            name=ident()
            if(index_name==name)call fail('enumerate needs two distinct bindings')
          end if
          if(ident()/='in')call fail('expected in')
          if(integer_loop)then
            if(.not.keyword('range'))call fail('typed iterator requires range')
            call range_args(range_ids)
            do j_range=1,3
              k=range_ids(j_range)
              if(v(k)%ty==0.and.v(k)%prec/=0)call fail('typed range requires integer bounds')
              range_ids(j_range)=int_builtin('i64',[k,0],1)
            end do
            source=0
          else if(index_name/='')then
            if(.not.keyword('enumerate'))call fail('two loop variables require enumerate')
            call need('(')
            call iteration_source(range_ids,source)
            if(source==0)call fail('enumerate expects a collection, vector or text')
            call need(')')
          else
            call iteration_source(range_ids,source)
          end if
        end if
        call bounds(i,last,margin,beg,finish)
        if(id=='def')then
          functions(nf)%first=beg;functions(nf)%last=finish
          functions(nf)%loop_return=has_loop_return(beg,finish)
          call register_procedure(nf,i)
        else
          call for_loop(name,range_ids,beg,finish,margin,ret,source,index_name,integer_loop)
          if(ret/=0)then
            ln=finish;idx=len(line(ln)%text)+1
          end if
        end if
        i=finish
      case('return')
        if(level==0)call fail('return outside def')
        ret=expr(1)
        if(next()/=' ')call fail('unexpected text after return')
        if(return_slot(level)/=0)call emit_return(ret)
      case('print','export')
        if(level/=0.and.id=='export')call fail('export must be at top level')
        call need('(')
        if(id=='print')then
          if(library)call fail('use export in a kernel')
          call print_line()
        else
          k=expr(1);call need(')')
          if(.not.library.or.outid/=0)call fail('expected a single kernel export')
          outid=k
        end if
      case default
        if(index('[.',next())>0)then
          call mutate_store(id)
        else
          call need('=');k=expr(1);call assign(id,k)
        end if
      end select
      if(ret/=0)then
        if(.not.checking)return
        ! Continue checking the tail without discarding the first return.
        if(returned==0)returned=ret
        ret=0
      end if
      if(next()/=' ')call fail('unexpected text')
      i=i+1
    end do
    if(returned/=0)ret=returned
  end subroutine
  subroutine parse()
    integer j,saved
    character(symbol_width),allocatable::root_names(:)
    integer,allocatable::root_bindings(:)
    call initialize_symbols()
    call read_unit(trim(filename),'<main>')
    if(session)then
      call session_parse()
    else
      call block_parse(1,modlast(1),0,j)
    end if
    if(library)then
      if(outid==0.or.nin==0)call fail('kernel needs input and export')
      if(any(v(:nn)%ty/=0))call fail('fixed kernel ABI requires real values')
    else if(nv==0.and..not.export_module.and..not.(checking.and.nf>0))then
      call fail('expected print, assert or save_csv')
    end if
    if(auditing)then
      saved=nb
      root_names=names(:nb)
      root_bindings=binding(:nb)
    end if
    call compile_procedures()
    if(borrow_check)call check_borrowed_storage()
    if(watchpoints.and.len_trim(focus_point)>0.and.focus_unit==0) &
      call fail('no executable statement at debug focus '//trim(focus_point))
    if(auditing)then
      call rewind_locals(0)
      names(:saved)=root_names;binding(:saved)=root_bindings
      scope=0;level=0;nb=saved;globals=saved
    end if
  end subroutine
end module
