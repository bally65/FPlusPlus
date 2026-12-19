  function buffer_name(id)result(s)
    integer,intent(in)::id
    character(:),allocatable::s
    s=name(id)//'%x'//kindstr(id)
  end function
  function tensor_params(k,n,where,mask)result(s)
    integer,intent(in)::k,n
    character(*),intent(in)::where
    integer,intent(in),optional::mask(:)
    integer j,p,nitems
    integer,allocatable::arg(:)
    character(:),allocatable::s
    p=k;nitems=n
    if(present(mask))nitems=3*n
    allocate(arg(nitems))
    do j=nitems,1,-1
      arg(j)=v(p)%b;p=v(p)%a
    end do
    s='[integer(8)::'
    do j=1,nitems
      if(j>1)s=s//','
      if(present(mask))then
        if(mod(j,3)==1)s=s//str(mask((j+2)/3))//','
      end if
      s=s//index_arg(arg(j),where)
    end do
    s=s//']'
    if(present(mask))s='reshape('//s//',[4,'//str(n)//'])'
  end function
  function static_dims(a)result(s)
    integer,intent(in)::a
    integer j
    character(:),allocatable::s
    s='[integer(8)::'
    do j=1,axes(a)
      if(j>1)s=s//','
      s=s//str(v(a)%d(j))
    end do
    s=s//']'
  end function
  subroutine tensor_map(i,a,b)
    integer,intent(in)::i,a,b
    character(:),allocatable::op,lft,rgt,s,z,p,x,y
    op=text_of(i)%text;z=name(i);p=kindstr(i);x=buffer_name(a);y=buffer_name(b)
    if(axes(a)==0.or.axes(b)==0)then
      if(axes(a)==0)then
        lft=x//'(0)';rgt=y//'(i)';s=name(b)
      else
        lft=x//'(i)';rgt=y//'(0)';s=name(a)
      end if
      call put('call tensor_allocate('//z//',int('//s//'%dims,8),'//p//','//location(i)//')')
      s=map_expression(i,op,lft,rgt,p)
      call put('do i=0,size('//buffer_name(i)//')-1')
      call put(buffer_name(i)//'(i)='//s)
      call put('end do')
      return
    end if
    if(axes(a)==axes(b))then
      ! Equal shapes need no broadcast descriptor or temporary stride tables.
      call put('if(all('//name(a)//'%dims=='//name(b)//'%dims))then')
      call put('call tensor_allocate('//z//',int('//name(a)//'%dims,8),'//p//','//location(i)//')')
      s=map_expression(i,op,x//'(i)',y//'(i)',p)
      call put('do i=0,size('//buffer_name(i)//')-1')
      call put(buffer_name(i)//'(i)='//s)
      call put('end do')
      call put('else')
    end if
    call put('block')
    call put('type(fpp_layout) :: plan')
    call put('integer :: m,w,ia,ib,sa,sb')
    call put('call tensor_layout('//name(a)//'%dims,'//name(b)//'%dims,plan,'//location(i)//')')
    call put('call tensor_allocate('//z//',int(plan%dims,8),'//p//','//location(i)//')')
    call put('m=size(plan%dims);w=plan%dims(m);sa=plan%sa(m);sb=plan%sb(m)')
    call put('do r=0,size('//buffer_name(i)//')/max(1,w)-1')
    call put('call tensor_offsets(plan,r,m-1,ia,ib)')
    call put('do j=0,w-1')
    lft=x//'(ia+sa*j)';rgt=y//'(ib+sb*j)'
    s=map_expression(i,op,lft,rgt,p)
    call put(buffer_name(i)//'(r*w+j)='//s)
    call put('end do')
    call put('end do')
    call put('end block')
    if(axes(a)==axes(b))call put('end if')
  end subroutine
  function map_expression(i,op,lft,rgt,p)result(s)
    integer,intent(in)::i
    character(*),intent(in)::op,lft,rgt,p
    character(:),allocatable::s
    select case(op)
    case('+','-','*','/')
      s=lft//op//rgt
    case('max','min','atan2','hypot')
      s=op//'(real('//lft//','//p//'),real('//rgt//','//p//'))'
    case default
      if(index(op,'cmp')/=1)call fail('unknown runtime operation')
      s='merge(1.0_'//p//',0.0_'//p//','//lft//op(4:)//rgt//')'
    end select
    if(aux(i)>0)s='max(0.0_'//p//','//s//')'
  end function
  subroutine tensor_gemm(i,a,b)
    integer,intent(in)::i,a,b
    character(:),allocatable::x,y,z,p
    x=buffer_name(a);y=buffer_name(b);z=buffer_name(i);p=kindstr(i)
    call put('block')
    call put('type(fpp_layout) :: plan')
    call put('integer :: m,k,n,bt,ia,ib,ic,offset')
    call put('real('//p//') :: left')
    call put('call tensor_product_setup('//name(a)//','//name(b)//','//name(i)//','//p//',plan,m,k,n,'//location(i)//')')
    if(array_preview)then
      call put('if(k==0)then')
      call put(z//'(:)=0')
      call put('else if(size('//z//')>0)then')
    end if
    call put('do bt=0,size('//z//')/(m*n)-1')
    call put('call tensor_offsets(plan,bt,size(plan%dims),ia,ib)')
    call put('ia=ia*m*k;ib=ib*k*n;ic=bt*m*n')
    ! A one-column result has no useful innermost column loop. Keep
    ! eight independent row accumulators with the original dot order.
    call put('if(n==1)then')
    call put('block')
    call put('real('//p//') :: sums(0:7),scalar')
    call put('integer :: prefix')
    call put('prefix=m-mod(m,8)')
    call put('do r=0,prefix-1,8')
    call put('sums=0')
    call put('do l=0,k-1')
    call put('do j=0,7')
    call put('sums(j)=sums(j)+'//x//'(ia+(r+j)*k+l)*'//y//'(ib+l)')
    call put('end do')
    call put('end do')
    call put(z//'(ic+r:ic+r+7)=sums')
    call put('end do')
    call put('do r=prefix,m-1')
    call put('scalar=0')
    call put('do l=0,k-1')
    call put('scalar=scalar+'//x//'(ia+r*k+l)*'//y//'(ib+l)')
    call put('end do')
    call put(z//'(ic+r)=scalar')
    call put('end do')
    call put('end block')
    call put('cycle')
    call put('end if')
    if(v(a)%prec==v(b)%prec)then
      if(v(i)%prec==4)then
        call put('if(mod(m,8)==0.and.mod(n,8)==0)then')
      else
        call put('if(mod(m,2)==0.and.mod(n,16)==0)then')
      end if
      call put('call fpp_leaf'//p//'(n,k,m,'//y//'(ib),n,'//x//'(ia),k,'//z//'(ic),n,.false.)')
      call put('cycle')
      call put('end if')
    end if
    call put('do r=0,m-1')
    call put('offset=ic+r*n')
    call put(z//'(offset:offset+n-1)=0')
    call put('do l=0,k-1')
    call put('left='//x//'(ia+r*k+l)')
    call put('do j=0,n-1')
    call put(z//'(offset+j)='//z//'(offset+j)+left*'//y//'(ib+l*n+j)')
    call put('end do')
    call put('end do')
    call put('end do')
    call put('end do')
    if(array_preview)call put('end if')
    call put('end block')
  end subroutine
  subroutine tensor_reduce_node(i,a,b)
    integer,intent(in)::i,a,b
    character(:),allocatable::op,x,z,s
    x=buffer_name(a);z=name(i);op=text_of(i)%text
    if(array_preview)then
      select case(op)
      case('min','max','argmin','argmax')
        call put('if(size('//x//')==0)call fpp_error("empty reduction has no extremum",'//location(i)//')')
      case('variance','stddev','norm')
        call put('if(size('//x//')==0)then')
        if(op=='norm')then
          call put(z//'=0')
        else
          call set_empty_nan(i,z)
        end if
        call put('else')
      end select
    end if
    select case(op)
    case('sum','mean')
      call emit_mapped_fold(i,a)
    case('dot')
      call put('if(any('//name(a)//'%dims/='//name(b)//'%dims))call fpp_error("dot shapes differ",'//location(i)//')')
      s=x//'(i)*'//buffer_name(b)//'(i)'
      call put(z//'=0')
      call put('do i=0,size('//x//')-1')
      call put(z//'='//z//'+'//s)
      call put('end do')
    case('min','max')
      call put(z//'='//op//'val('//x//')')
    case('argmin','argmax')
      call put(z//'='//op(4:)//'loc('//x//',dim=1)-1')
    case('norm','variance','stddev')
      call scaled_moment(op,x,z,'size('//x//')')
      if(array_preview)call put('end if')
    end select
  end subroutine
  subroutine tensor_unary_node(i,a)
    integer,intent(in)::i,a
    integer r
    character(:),allocatable::op,x,z,sh,p,s,t,w,h,term
    x=buffer_name(a);z=buffer_name(i);op=text_of(i)%text;p=kindstr(i);r=axes(a)
    sh='int('//name(a)//'%dims,8)'
    if(op=='flatten')sh='[size('//x//',kind=8)]'
    if(op=='transpose')then
      h=name(a)//'%dims('//str(r-1)//')';w=name(a)//'%dims('//str(r)//')'
      sh='int(['//name(a)//'%dims(:'//str(r-2)//'),'//w//','//h//'],8)'
    end if
    call put('call tensor_allocate('//name(i)//','//sh//','//p//','//location(i)//')')
    if(op=='flatten'.or.op=='f32'.or.op=='f64')then
      call put(z//'(:)='//x//'(:)');return
    end if
    if(op=='transpose')then
      call put('do l=0,size('//x//')-1,max(1,'//w//'*'//h//')')
      call put('do j=0,'//w//'-1')
      call put('do i=0,'//h//'-1')
      call put(z//'(l+j*'//h//'+i)='//x//'(l+i*'//w//'+j)')
      call put('end do')
      call put('end do')
      call put('end do')
      return
    end if
    if(op=='softmax'.or.op=='log_softmax')then
      if(array_preview)call put('if(size('//x//')>0)then')
      call softmax_rows(op,x,z,'size('//x//')',name(a)//'%dims('//str(r)//')')
      if(array_preview)call put('end if')
      return
    end if
    call put('do i=0,size('//x//')-1')
    t=x//'(i)'
    select case(op)
    case('relu')
      s='max(0.0_'//p//','//t//')'
    case('sigmoid')
      term='exp(-abs('//t//'))'
      s='merge(1.0_'//p//','//term//','//t//'>=0)/(1.0_'//p//'+'//term//')'
    case('isinf','isfinite','isnan','signbit')
      term=classify_fp(op,t,v(i)%prec)
      s='merge(1.0_'//p//',0.0_'//p//','//term//')'
    case('ceil','floor','trunc','round')
      term='aint('//t//')';s=term
      if(op=='round')s='anint('//t//')'
      if(op=='floor')s=term//'-merge(1.0_'//p//',0.0_'//p//','//t//'<'//term//')'
      if(op=='ceil')s=term//'+merge(1.0_'//p//',0.0_'//p//','//t//'>'//term//')'
    case default
      if(op=='cos'.and.split_trig)op='fpp_cos'//p
      s=op//'('//t//')'
    end select
    call put(z//'(i)='//s)
    call put('end do')
  end subroutine
  ! A program's tensor rank is fixed by its type, even when extents are
  ! supplied at execution. Specialize small-rank indexing without a temporary
  ! descriptor. The same bounds apply to reads and to writes, before narrowing.
  ! A proof only removes the Python-style negative-index adjustment. Never
  ! omit integer conversion, finiteness, lower-bound or upper-bound checks.
  ! Limit the walk even on a shared expression DAG. Unknown means normalize.
  recursive logical function nonnegative_index(id,budget)result(proven)
    integer,intent(in) :: id
    integer,intent(inout) :: budget
    integer start,step
    proven=.false.
    if(id<1.or.id>nn.or.budget<=0)return
    budget=budget-1
    select case(v(id)%op)
    case('iconst')
      proven=v(id)%ival>=0
    case('const')
      proven=v(id)%prec==0.and.v(id)%x>=0
    case('iterator')
      start=aux(id)
      if(start<=0.or.start>=id)return
      if(v(start)%op/='rangestart')return
      step=aux(start)
      if(step<=0.or.step>=start)return
      ! A positive literal step preserves a nonnegative lower bound,
      ! including nested ranges beginning at an outer index plus one.
      select case(v(step)%op)
      case('iconst')
        if(v(step)%ival<=0)return
      case('const')
        if(v(step)%prec/=0.or.v(step)%x<=0)return
      case default
        return
      end select
      proven=nonnegative_index(v(start)%a,budget)
    case('+','iop')
      if(v(id)%op=='iop'.and.aux(id)/=1)return
      if(.not.nonnegative_index(v(id)%a,budget))return
      proven=nonnegative_index(v(id)%b,budget)
    end select
  end function

  subroutine scalar_offset(a,chain,where)
    integer,intent(in)::a,chain
    character(*),intent(in)::where
    integer rank,ids(4),j,t,budget
    character(:),allocatable::dim,slot
    rank=axes(a)
    if(rank>size(ids))then
      call put('i=tensor_index('//name(a)//','//tensor_params(chain,rank,where)//','//where//')')
      return
    end if
    t=chain
    do j=rank,1,-1
      ids(j)=v(t)%b;t=v(t)%a
    end do
    call put('block')
    call put('integer(8) :: subscript')
    do j=1,rank
      dim=name(a)//'%dims('//str(j)//')'
      slot=index_arg(ids(j),where)
      call put('subscript='//slot)
      if(array_preview)then
        budget=32
        if(.not.nonnegative_index(ids(j),budget))call put('if(subscript<0)subscript=subscript+'//dim)
      end if
      call put('if(subscript<0.or.subscript>='//dim//')call fpp_error("tensor index out of bounds",'//where//')')
      if(j==1)then
        call put('i=int(subscript)')
      else
        call put('i=i*'//dim//'+int(subscript)')
      end if
    end do
    call put('end block')
  end subroutine
  subroutine emit_dynamic(i)
    integer,intent(in)::i
    integer a,b,p,r,k
    character(:),allocatable::x,z,where,d,op
    a=v(i)%a;b=v(i)%b;op=trim(v(i)%op);z=buffer_name(i);where=location(i)
    p=v(i)%prec;r=axes(i)
    if(a>0)x=buffer_name(a)
    ! Formats and specialized kernels below require nonempty inputs.
    if(array_preview)then
      select case(op)
      case('tensor_xor','tensor_guarded','tensor_xor_ok','tensor_band','tensor_fft')
        call put('if(size('//x//')==0.or.size('//buffer_name(b)//')==0)'// &
                 'call fpp_error("empty specialized operand",'//where//')')
      case('tensor_pack','tensor_qlinear','tensor_walsh')
        call put('if(size('//x//')==0)call fpp_error("empty specialized operand",'//where//')')
      end select
    end if
    select case(op)
    case('tensor_pack')
      d='0_8'
      if(b>0)d=index_arg(b,where)
      call put('call fp_pack('//name(a)//','//str(aux(i))//','//d//','//name(i)//','//where//')')
    case('tensor_unpack')
      call put('call fp_unpack('//name(a)//','//str(aux(i))//','//str(r)//','//name(i)//','//where//')')
    case('tensor_qlinear')
      call put('call fp_linear('//name(a)//','//name(b)//','//str(aux(i))//','//name(i)//','//where//')')
    case('tensor_guarded','tensor_xor_ok')
      call put('block')
      call put('integer :: m,n,cols')
      call put('m='//name(a)//'%dims(1);n='//name(a)//'%dims(2);cols='//name(b)//'%dims(2)')
      call put('if(n/='//name(b)//'%dims(1))call fpp_error("matmul inner dimensions differ",'//where//')')
      d=x//','//buffer_name(b)//','
      if(op=='tensor_guarded')then
        call put('call tensor_allocate('//name(i)//',[int(m,8),int(cols,8)],8,'//where//')')
        call put('call fpp_xor_or_ordered('//d//z//',m,n,cols)')
      else
        call put(name(i)//'=merge(1.0_8,0.0_8,fpp_xor_cert('//d//'m,n,cols))')
      end if
      call put('end block')
    case('tensor_walsh')
      call put('call fpp_walsh64('//name(a)//','//name(i)//','//where//')')
    case('tensor_xor')
      call put('call fpp_xor_mm('//name(a)//','//name(b)//','//name(i)//','//where//')')
    case('tensor_fft')
      call put('call fpp_fft2('//name(a)//','//name(b)//','//name(i)//','//where//')')
    case('tensor_band')
      call put('call fpp_band('//name(a)//','//name(b)//','//name(i)//','//where//')')
    case('tensor_csr')
      k=v(a)%a
      d=name(v(v(k)%a)%b)//','//name(v(k)%b)//','//name(v(a)%b)
      call put('call fpp_spmv('//d//','//name(b)//','//name(i)//','//where//')')
    case('tensor_csv')
      call put('block')
      call put('integer(8) :: dims(2)')
      call put('integer :: rc')
      call put('real(8), allocatable :: data(:)')
      if(b>0)then
        call put('call check_path('//filepath(i)//','//where//')')
        call put('dims='//tensor_params(b,2,where))
      else
        call put('call csv_extents('//filepath(i)//',dims,'//where//')')
      end if
      call put('call tensor_allocate('//name(i)//',dims,'//str(p)//','//where//')')
      if(array_preview)call put('if(size('//z//')==0)call fpp_error("empty CSV input",'//where//')')
      if(p==8)then
        call put('call read_table('//filepath(i)//','//z//',int(dims(2)))')
      else
        call put('allocate(data(0:size('//z//')-1),stat=rc)')
        call put('if(rc/=0)call fpp_error("CSV temporary allocation",'//where//')')
        call put('call read_table('//filepath(i)//',data,int(dims(2)))')
        call put('if(any(abs(data)>huge(1.0)))call fpp_error("FP32 conversion overflow",'//where//')')
        call put(z//'(:)=data')
      end if
      call put('end block')
    case('tensor_wrap')
      d=static_dims(a)
      call put('call tensor_allocate('//name(i)//','//d//','//str(p)//','//where//')')
      call put(z//'(:)='//ref(a))
    case('tensor_clone')
      call write_value(i,a)
    case('tensor_init')
      d=tensor_params(b,r,where)
      if(a>0)then
        call put('call tensor_reshape('//name(i)//','//d//','//str(p)//',size('//x//'),'//where//')')
      else
        call put('call tensor_allocate('//name(i)//','//d//','//str(p)//','//where//')')
      end if
      select case(text_of(i)%text)
      case('reshape')
        call put(z//'(:)='//x//'(:)')
      case('arange')
        call put('do i=0,size('//z//')-1')
        call put(z//'(i)=real(i,'//str(p)//')')
        call put('end do')
      case('ones')
        call put(z//'(:)=1')
      case('zeros')
        call put(z//'(:)=0')
      end select
    case('tensor_at')
      call scalar_offset(a,b,where)
      call put(name(i)//'='//x//'(i)')
    case('tensor_put')
      k=v(b)%b
      call scalar_offset(a,v(b)%a,where)
      call put(x//'(i)='//ref(k))
    case('tensor_slice')
      d=tensor_params(b,axes(a),where,v(i)%stride)
      call put('block')
      call put('integer :: off, stride('//str(r)//')')
      call put('call tensor_section('//name(a)//','//d//','//name(i)//',stride,off,'//str(p)//','//where//')')
      ! tensor_section already validated every bound and signed step.
      ! For a vector, position is the only coordinate. For a matrix, peel
      ! the row offset out of the inner loop instead of repeated division.
      select case(r)
      case(1)
        call put('do j=0,size('//z//')-1')
        call put(z//'(j)='//x//'(off+j*stride(1))')
        call put('end do')
      case(2)
        call put('block')
        call put('integer :: row,cols,base')
        call put('cols='//name(i)//'%dims(2)')
        call put('do row=0,'//name(i)//'%dims(1)-1')
        call put('base=off+row*stride(1)')
        call put('do j=0,cols-1')
        call put(z//'(row*cols+j)='//x//'(base+j*stride(2))')
        call put('end do')
        call put('end do')
        call put('end block')
      case default
        call put('do j=0,size('//z//')-1')
        call put(z//'(j)='//x//'(tensor_pick(j,'//name(i)//'%dims,stride,off))')
        call put('end do')
      end select
      call put('end block')
    case('tensor_dim')
      select case(text_of(i)%text)
      case('size')
        call put(name(i)//'=size('//x//',kind=8)')
      case('len')
        call put(name(i)//'='//name(a)//'%dims(1)')
      case('dim')
        call put(name(i)//'=tensor_dim('//name(a)//','//index_arg(b,where)//','//where//')')
      end select
    case('tensor_bin')
      call tensor_map(i,a,b)
    case('tensor_axis')
      d='call tensor_axis_fold('//name(a)//','//index_arg(b,where)//','
      if(aux(i)==1)then
        d=d//'.true.,'
      else
        d=d//'.false.,'
      end if
      d=d//fstring(text_of(i)%text)//','//str(p)//','//where//','
      if(r==0)then
        call put('block')
        call put('type(fpp_tensor) :: single')
        call put(d//'single)')
        call put(name(i)//'=single%x'//str(p)//'(0)')
        call put('end block')
      else
        call put(d//name(i)//')')
      end if
    case('tensor_reduce')
      call tensor_reduce_node(i,a,b)
    case('tensor_unary')
      call tensor_unary_node(i,a)
    case('tensor_mat')
      call tensor_gemm(i,a,b)
    case default
      call fail('internal dynamic operation '//op)
    end select
  end subroutine
