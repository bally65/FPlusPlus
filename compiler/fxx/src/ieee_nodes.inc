  integer function observation_type(p)result(t)
    integer,intent(in) :: p
    integer j
    type(record_spec) spec
    do j=1,nrecords
      if(.not.records(j)%observation)cycle
      if(records(j)%prec(1)==p)then
        t=record_key-j
        return
      end if
    end do
    spec%observation=.true.;spec%n=2;spec%name='FPObservation'
    allocate(spec%fields(2),spec%ty(2),spec%prec(2))
    spec%fields=[character(5)::'value','flags']
    spec%ty=[0,4];spec%prec=[p,8]
    call append_record(spec)
    t=record_key-nrecords
  end function

  integer function ieee_node(id,args,m)result(k)
    character(*),intent(in) :: id
    integer,intent(in) :: args(:),m
    integer a,i,start,p,t,chain,items_to_use(5)
    if(library.or.session)call fail('IEEE operations require a native CPU program',1701)
    select case(id)
    case('fp_bits','fp_from_bits')
      if(m/=1)call fail('expected one scalar argument for '//id,1701)
      a=args(1)
      if(axes(a)/=0)call fail('IEEE bit conversion requires a scalar',1701)
      if(id=='fp_bits')then
        p=v(a)%prec
        if(v(a)%ty/=0.or.(p/=4.and.p/=8))call fail('fp_bits requires f32 or f64',1701)
        k=add(node(op='fp_bits',a=a,ty=p+16,prec=8))
      else
        if(v(a)%ty/=20.and.v(a)%ty/=24)call fail('fp_from_bits requires u32 or u64',1701)
        k=add(node(op='fp_from_bits',a=a,prec=v(a)%ty-16))
      end if
    case('fp_probe','fma')
      if(id=='fma')then
        if(m/=3)call fail('fma expects three real scalars',1701)
        start=1;items_to_use(1)=int_literal(5_int64,4)
      else
        if(m/=4.and.m/=5)call fail('fp_probe expects op, x, y, z and optional rounding mode',1701)
        start=2;items_to_use(1)=typed_value(args(1),4,8)
      end if
      p=v(args(start))%prec
      if(p/=4.and.p/=8)call fail('use explicit f32 or f64 inputs',1701)
      do i=1,3
        a=args(start+i-1)
        if(axes(a)/=0.or.v(a)%ty/=0.or.v(a)%prec/=p)call fail('expected same-precision real scalars',1701)
        items_to_use(i+1)=a
      end do
      if(m==5)then
        items_to_use(5)=typed_value(args(5),4,8)
      else
        items_to_use(5)=int_literal(0_int64,4)
      end if
      chain=items(items_to_use)
      t=0
      if(id=='fp_probe')t=observation_type(p)
      k=add(node(op=id,a=chain,ty=t,prec=p))
    case default
      call fail('invalid IEEE operation')
    end select
  end function
