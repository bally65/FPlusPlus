  ! A function value is a signature-specific dispatch tag. A closure adds
  ! one typed, immutable environment value, often a struct with many fields.
  integer function callable_type(ty,p,n,bound)result(t)
    integer,intent(in)::ty(0:),p(0:),n
    logical,intent(in)::bound
    integer i
    type(record_spec) spec
    if(bound.and.n<1)call fail('closure type requires an environment')
    do i=1,nrecords
      if(.not.records(i)%callable)cycle
      if(records(i)%bound.neqv.bound)cycle
      if(ubound(records(i)%arg_ty,1)/=n)cycle
      if(.not.all(records(i)%arg_ty==ty(:n)))cycle
      if(.not.all(records(i)%arg_prec==p(:n)))cycle
      t=record_key-i;return
    end do
    spec%name='fn'
    if(bound)spec%name='closure'
    spec%callable=.true.;spec%bound=bound
    spec%n=merge(2,1,bound)
    allocate(spec%ty(spec%n),spec%prec(spec%n),spec%fields(spec%n),spec%arg_ty(0:n),spec%arg_prec(0:n))
    spec%arg_ty(:)=ty(0:n);spec%arg_prec(:)=p(0:n)
    spec%ty(1)=4;spec%prec(1)=8;spec%fields(1)='tag'
    if(bound)then
      spec%ty(2)=ty(1);spec%prec(2)=p(1);spec%fields(2)='environment'
    end if
    call append_record(spec)
    t=record_key-nrecords
  end function

  recursive integer function read_callable(bound)result(t)
    logical,intent(in)::bound
    integer,allocatable::types(:),kinds(:)
    integer n
    allocate(types(0:max_params+1),kinds(0:max_params+1))
    call need('[')
    n=0
    do
      if(n>max_params)call fail('function type exceeds FPP_MAX_PARAMS')
      n=n+1
      call read_type(types(n),kinds(n))
      if(eat(']'))exit
      call need(',')
    end do
    types(0)=types(n);kinds(0)=kinds(n)
    t=callable_type(types,kinds,n-1,bound)
  end function

  integer function function_value(j,arg)result(k)
    integer,intent(in)::j,arg
    integer t,env
    if(j==0)call fail('function values require a typed declaration')
    if(library)call fail('function values require program mode')
    associate(spec=>procs(j))
      env=0
      if(arg/=0)then
        if(spec%argc<1)call fail('cannot bind a nullary function')
        env=typed_value(arg,spec%ty(1),spec%prec(1))
      end if
      t=callable_type(spec%ty,spec%prec,spec%argc,arg/=0)
      k=add(node(op='fnvalue',a=env,ty=t,prec=8))
      aux(k)=j
    end associate
  end function

  logical function callable_value(k)result(ok)
    integer,intent(in)::k
    ok=.false.
    if(k<1)return
    if(.not.is_record(k))return
    ok=records(record_key-v(k)%ty)%callable
  end function

  integer function find_binding(id)result(k)
    character(*),intent(in)::id
    integer j
    j=bound_slot(id,.false.)
    if(j>0)then
      k=binding(j);return
    end if
    k=0
  end function

  integer function indirect_call(a,args,m)result(k)
    integer,intent(in)::a,args(:),m
    integer r,first,i,b,chain
    if(.not.callable_value(a))call fail('expected a function value')
    r=record_key-v(a)%ty
    associate(spec=>records(r))
      first=merge(1,0,spec%bound)
      if(first+m/=ubound(spec%arg_ty,1))call fail('function value argument count')
      chain=0
      do i=1,m
        b=typed_value(args(i),spec%arg_ty(first+i),spec%arg_prec(first+i))
        chain=add(node(op='item',a=chain,b=b))
      end do
      k=add(node(op='invoke_fn',a=a,b=chain,prec=spec%arg_prec(0),ty=spec%arg_ty(0)))
    end associate
  end function
