module lower
  use tree
  implicit none
  integer::unit,gu,ng,leaves(16),nl,ops,current_first=1,unit_offset=0
  integer,allocatable :: last_read(:)
  integer :: checked_end=0,count_last=0,cleanup_slot=0
  logical::eligible,split_trig
  logical::gnu_signed_lowering=.false.
  logical,allocatable :: read_only(:),emit_body(:)
  integer,allocatable::fixed_text(:),destination(:)
  integer::map_h,map_w,period,fused_maps=0
contains
  include 'runtime_io.inc'
  include 'tracing.inc'
  include 'observer.inc'
  include 'units.inc'
  include 'ffi_emit.inc'
  include 'procedure_emit.inc'
  include 'callable_emit.inc'
  include 'result_emit.inc'
  include 'text_emit.inc'
  include 'constant_text.inc'
  include 'container_emit.inc'
  include 'record_emit.inc'
  include 'ieee_emit.inc'
  include 'session_emit.inc'
  include 'effects.inc'
  include 'tensors.inc'
  include 'tensor_emit.inc'
  include 'reduction_emit.inc'
  include 'seven_emit.inc'
  recursive function name(i)result(s)
    integer,intent(in)::i
    character(:),allocatable::s
    if(allocated(destination))then
      if(destination(i)/=0)then
        s=name(abs(destination(i)))
        if(destination(i)<0)s=s//'%field3'
        return
      end if
    end if
    s='z'//local_number(i)
    if(.not.allocated(read_only))return
    if(i<1.or.i>size(read_only))return
    if(.not.read_only(i))return
    s='z'//local_number(v(i)%a)
    if(v(i)%op=='member')s=s//'%field'//str(aux(i))
  end function
  function classify_fp(op,x,prec)result(s)
    ! Test the exponent and fraction in IEEE binary32/64. This also covers
    ! toolchains built without the optional ieee_arithmetic module.
    character(*),intent(in)::op,x
    integer,intent(in)::prec
    character(:),allocatable::s,bits,mask,exponent,fraction
    integer n,e
    n=merge(52,23,prec==8)
    e=merge(11,8,prec==8)
    bits='transfer('//x//',0_'//str(prec)//')'
    exponent='ibits('//bits//','//str(n)//','//str(e)//')'
    fraction='ibits('//bits//',0,'//str(n)//')'
    mask=str(2**e-1)
    select case(op)
    case('isfinite');s='('//exponent//'/='//mask//')'
    case('isnan');s='('//exponent//'=='//mask//'.and.'//fraction//'/=0)'
    case('isinf');s='('//exponent//'=='//mask//'.and.'//fraction//'==0)'
    case('signbit');s='btest('//bits//','//str(n+e)//')'
    end select
  end function
  function kindstr(i)result(s)
    integer,intent(in)::i
    character(:),allocatable::s
    s=str(max(4,v(i)%prec))
  end function
  function val(i)result(s)
    integer,intent(in)::i
    character(:),allocatable::s
    character(40) buf
    if(v(i)%prec==0)then
      s='('//str(int(v(i)%x))//')'
    else
      if(v(i)%prec==8)then
        write(buf,'(dp,rn,ss,es26.17e3)')v(i)%x
      else
        ! G0 may drop the leading zero on Flang but retain it with GNU.
        ! Emit nine significant digits and a fixed-width decimal exponent.
        write(buf,'(dp,rn,ss,es18.8e3)')real(v(i)%x,4)
      end if
      s='('//trim(adjustl(buf))//'_'//kindstr(i)//')'
    end if
  end function
  subroutine put(s)
    character(*),intent(in)::s
    ! Different native threads can enter the same helper simultaneously.
    ! Request automatic locals explicitly, including in checked GNU builds.
    if(system_mode)then
      if(index(s,'subroutine ')==1.or.index(s,'function ')==1.or.index(s,'integer function ')==1.or. &
          index(s,'integer(8) function ')==1.or.index(s,'integer(16) function ')==1.or. &
          index(s,'logical function ')==1.or.index(s,'impure elemental ')==1)then
        call wrapped(unit,'recursive '//s)
        return
      end if
    end if
    call wrapped(unit,s)
  end subroutine
  subroutine wrapped(file,s)
    integer,intent(in)::file
    character(*),intent(in)::s
    integer::j
    j=1
    do while(len(s)-j>=120)
      write(file,'(a)')s(j:j+109)//'&'
      write(file,'(a)',advance='no')'&'
      j=j+110
    end do
    write(file,'(a)')s(j:)
  end subroutine
  subroutine mark(i,force)
    integer,intent(in)::i
    logical,intent(in)::force
    if(i==0)return
    v(i)%refs=v(i)%refs+1;v(i)%live=.true.
    if(v(i)%op/='const'.and.v(i)%op/='item')then
      if(force.or.v(i)%refs>1)v(i)%material=.true.
    end if
  end subroutine
  subroutine visit_node(i)
    integer,intent(in)::i
    logical::barrier
    barrier=.false.
    select case(v(i)%op)
    case('tensor_axis','tensor_pack','tensor_unpack','tensor_qlinear', &
         'tensor_guarded','tensor_xor_ok','tensor_walsh','tensor_xor','tensor_fft','tensor_csr','tensor_band', &
         'tensor_csv','tensor_wrap','tensor_clone','tensor_init','tensor_bin','tensor_unary','tensor_dim','tensor_reduce', &
        'tensor_mat','tensor_at','tensor_put','tensor_slice')
      barrier=.true.;v(i)%material=.true.
    case('default_key','startswith','endswith','native_bytes','fields','join_fields','count_fields','strip_text', &
         'byte_chr','base64_encode','format_fixed','format_shortest','format_general')
      barrier=.true.;v(i)%material=.true.
    case('null_ptr','is_null','construct','member','enum','fnvalue','invoke_fn','result_ok','result_err','try_value','deferred')
      barrier=.true.;v(i)%material=.true.
    case('new_store','clear_store','clone','push_item','put_item','fetch','add_key','has','key_at','remove', &
        'discard','reserve','length','capacity')
      barrier=.true.;v(i)%material=.true.
    case('text','concat','repeat','byte_len','text_len','ord','chr','text_at','text_slice','text_cmp','text_arg', &
         'read_text','read_bytes','str','bytes','hex','find','file_exists','parse_int','parse_real','writefile')
      barrier=.true.;v(i)%material=.true.
    case('fp_probe','fp_bits','fp_from_bits','fma')
      barrier=.true.;v(i)%material=.true.
    case('iop','icast','iabs','isum','int_arg','call','formal','nresult','monotime')
      barrier=.true.;v(i)%material=.true.
    case('rangestart','body','endbody','setret','break','continue','result','iterator')
      barrier=.true.;v(i)%material=.true.
      if(v(i)%op=='rangestart')call mark(aux(i),.true.)
    case('transpose')
      barrier=.true.
      if(target=='gpu'.or.target=='auto')v(i)%material=.true.
    case('softmax','log_softmax','variance','stddev','norm','sigmoid', &
         'argmin','argmax','minval','maxval')
      v(i)%material=.true.
      barrier=.true.
    case('sourcepoint','cleanup', &
         'display','label','assertion','branch','otherwise','endbranch','loopstart','loopguard','loopend','update','save', &
         'csv','arg','argc','join','carry','copy','slice','index')
      barrier=.true.
      v(i)%material=.true.
    case('broadcast')
      barrier=.true.
    case('matmul','at','list','item','section','seven','walsh_kernel','xor_kernel','xor_guarded')
      barrier=.true.
      if(v(i)%op/='item')v(i)%material=.true.
    case('input','sum','mean','dot')
      v(i)%material=.true.
      barrier=target=='gpu'.or.(target=='auto'.and.v(v(i)%a)%n>=1048576)
    end select
    call mark(v(i)%a,barrier)
    call mark(v(i)%b,barrier)
  end subroutine
  subroutine plan()
    integer j,i
    if(library)then
      call mark(outid,.true.)
      if(v(outid)%op=='input'.or.v(outid)%op=='const')call fail('export must compute a value')
    else
      do j=1,nv
        call mark(views(j),.true.)
      end do
      do j=1,nn
        select case(v(j)%op)
        case('tensor_axis','tensor_pack','tensor_unpack','tensor_qlinear', &
         'tensor_guarded','tensor_xor_ok','tensor_walsh','tensor_xor','tensor_fft','tensor_csr','tensor_band', &
             'csv','tensor_csv','tensor_init','tensor_at','tensor_bin','tensor_mat','tensor_slice','tensor_dim')
          call mark(j,.true.)
        case('fp_probe','fma','deferred','try_value','fields','join_fields','count_fields','strip_text', &
             'byte_chr','base64_encode','format_fixed','format_shortest','format_general')
          call mark(j,.true.)
        case('member')
          if(aux(j)==3.and.records(record_key-v(v(j)%a)%ty)%is_result)call mark(j,.true.)
        case('fetch','key_at','read_text','read_bytes','text_arg','text_at','text_slice','parse_int','parse_real','chr','ord', &
             'iop','icast','iabs','isum','int_arg','call','invoke_fn','formal','nresult')
          call mark(j,.true.)
        end select
      end do
    end if
    if(session)then
      do j=1,size(prev_frame%ids)
        call mark(prev_frame%ids(j),.true.)
      end do
      if(save_frame)then
        do j=1,size(next_frame%ids)
          call mark(next_frame%ids(j),.true.)
        end do
      end if
    end if
    ! Numbering is topological. Walk in reverse to avoid recursion on long
    ! lists or generated chains, even when the same node has many parents.
    do i=nn,1,-1
      if(v(i)%live)call visit_node(i)
    end do
    do j=1,nin
      if(.not.v(inputs(j))%live)call fail('unused kernel input')
    end do
    ! A checked runtime binary is an observation root in addition to its
    ! consumers. With exactly one immediately following ReLU, use the same
    ! destination. No statement can mutate an operand between these nodes.
    if(.not.session)then
      do i=2,nn
        if(.not.v(i)%live.or.v(i)%op/='tensor_unary')cycle
        if(v(i)%a/=i-1.or.v(i-1)%op/='tensor_bin'.or.v(i-1)%refs/=2)cycle
        if(text_of(i)%text/='relu')cycle
        v(i-1)%material=.false.;v(i)%op='tensor_bin';aux(i)=i-1
        v(i)%a=v(i-1)%a;v(i)%b=v(i-1)%b;text_of(i)%text=text_of(i-1)%text
      end do
    end if
    ! Bound the size of one fused expression, including long chains of unique nodes.
    do i=1,nn
      if(.not.v(i)%live)cycle
      if(v(i)%depth>1.and.mod(v(i)%depth,12)==0.and.v(i)%op/='item')v(i)%material=.true.
    end do
    call plan_reductions()
  end subroutine
  recursive function formula(i,root,ix)result(s)
    integer,intent(in)::i,root
    character(*),intent(in)::ix
    character(:),allocatable::s,x,y,op,p
    integer::a,b
    a=v(i)%a;b=v(i)%b;op=trim(v(i)%op);p=kindstr(i)
    if(v(i)%prec>4)eligible=.false.
    if(i/=root.and.v(i)%material)then
      s=name(i)
      if(v(i)%d(1)>0)then
        s=s//'('//ix//')'
      else
        eligible=.false.
      end if
      if(.not.any(leaves(:nl)==i))then
        if(nl<size(leaves))then
          nl=nl+1;leaves(nl)=i
        else
          eligible=.false.
        end if
      end if
      return
    end if
    if(op=='transpose')then
      eligible=.false.
      y=transposed_index(i,ix)
      s=formula(a,root,y)
      return
    end if
    if(op=='broadcast')then
      eligible=.false.
      if(period==v(a)%n.and.map_h==0.and.repeated_suffix(i))then
        y='j'
      else
        y=broadcast_index(ix,v(i)%d(:count(v(i)%d>0)),v(a)%d(:count(v(a)%d>0)))
      end if
      s=formula(a,root,y)
      return
    end if
    x='';y=''
    if(a>0)x=formula(a,root,ix)
    if(b>0)y=formula(b,root,ix)
    ops=ops+1
    select case(op)
    case('iconst');s=int_token(i);ops=ops-1
    case('iop','icast','iabs','bit_not','popcount','realdiv')
      eligible=.false.;s=integer_expression(i,x,y)
    case('const');s=val(i);ops=ops-1
    case('arange');s='real('//ix//',4)';ops=ops-1
    case('ones');s='1.0_4';ops=ops-1
    case('zeros');s='0.0_4';ops=ops-1
    case('reshape');s=x;ops=ops-1
    case('+','-','*','/')
      if(op=='/'.and.v(a)%prec==0)x='real('//x//','//p//')'
      s='('//x//op//y//')'
    case('cmp==','cmp/=','cmp<','cmp>','cmp<=','cmp>=')
      eligible=.false.
      s='merge(1.0_'//p//',0.0_'//p//','//x//op(4:)//y//')'
    case('relu');s='max(0.0_'//p//',real('//x//','//p//'))'
    case('sqrt','tanh','exp','abs');s=op//'(real('//x//','//p//'))'
    case('sin','cos','tan','asin','acos','atan','sinh','cosh','log','log10','erf')
      if(op=='erf')eligible=.false.
      if(op=='cos'.and.split_trig)op='fpp_cos'//p
      s=op//'(real('//x//','//p//'))'
    case('isfinite','isnan','isinf','signbit')
      eligible=.false.
      x='real('//x//','//p//')'
      s=classify_fp(op,x,v(i)%prec)
      s='merge(1.0_'//p//',0.0_'//p//','//s//')'
    case('trunc','round','floor','ceil')
      eligible=.false.
      x='real('//x//','//p//')'
      s='aint('//x//')'
      if(op=='round')s='anint('//x//')'
      if(op=='floor')s='('//s//'-merge(1.0_'//p//',0.0_'//p//','//x//'<'//s//'))'
      if(op=='ceil')s='('//s//'+merge(1.0_'//p//',0.0_'//p//','//x//'>'//s//'))'
    case('atan2','hypot','min','max')
      if(op=='hypot')eligible=.false.
      s=op//'(real('//x//','//p//'),real('//y//','//p//'))'
    case('f32','f64');s='real('//x//','//p//')'
    case default;call fail('internal lowering error '//op)
    end select
  end function
  subroutine declare(i)
    integer,intent(in)::i
    character(:),allocatable::s,attr,d
    if(destination(i)/=0)return
    if(fixed_text(i)>=0)then
      call define_constant_text(i)
      return
    end if
    select case(v(i)%op)
    case('sourcepoint','cleanup', &
         'display','label','assertion','branch','otherwise','endbranch','loopstart','loopguard','loopend','update','save', &
         'body','endbody','setret','rangestart','break','continue','writefile','push_item','put_item','add_key', &
         'clear_store','remove','discard','reserve','tensor_put')
      return
    end select
    attr='';d=''
    if(i==outid.or.v(i)%op=='input'.or.v(i)%op=='formal')then
      attr=',intent(in)'
      if(i==outid)attr=',intent(out)'
      if(v(i)%d(1)>0)d='(0:'//str(v(i)%n-1)//')'
    else if(v(i)%d(1)>0)then
      d='(:)';attr=',allocatable'
    end if
    if(v(i)%op=='nresult'.and.caller_result(i))then
      attr=',intent(out)'
      ! Reuse a caller-owned tensor buffer. Every path fills the result,
      ! including the zero initialization of native output arguments.
      if(is_dynamic(i))attr=',intent(inout)'
    end if
    s=storage_name(v(i)%ty,v(i)%prec,v(i)%op=='formal')//attr//' :: '//name(i)//d
    call put(s)
  end subroutine
  subroutine mat(i)
    integer,intent(in)::i
    integer::a,b,m,n,k,cut,h,rows,width
    character(:),allocatable::x,y,z,nnn,kk,s
    a=v(i)%a;b=v(i)%b;k=v(a)%d(count(v(a)%d>0));m=v(a)%n/k;n=max(1,v(b)%d(2))
    x=name(a);y=name(b);z=name(i);kk=str(k);nnn=str(n);cut=n-mod(n,16)
    ! FP64 takes twice the register space. Select smaller tiles without reassociating sums.
    rows=merge(8,2,v(i)%prec==4)
    width=merge(8,16,v(i)%prec==4)
    if(mod(m,rows)==0.and.mod(n,width)==0)then
      call put('block')
      call put('integer,parameter :: w='//str(width)//', h='//str(rows))
      call put('real('//kindstr(i)//') :: tile(0:w-1,0:h-1), rhs(0:w-1)')
      call put('do r=0,'//str(m-1)//',h')
      call put('do j=0,'//str(n-1)//',w')
      call put('tile=0')
      call put('do l=0,'//str(k-1))
      s='l*'//nnn//'+j'
      ! In a resident adaptive bundle, pack each K x 8 stripe once at setup.
      if(target=='adaptive')s='j*'//kk//'+l*w'
      call put('rhs='//y//'('//s//':'//s//'+w-1)')
      do h=0,rows-1
        s='tile(:,'//str(h)//')'
        call put(s//'='//s//'+'//x//'((r+'//str(h)//')*'//kk//'+l)*rhs')
      end do
      call put('end do')
      do h=0,rows-1
        s='(r+'//str(h)//')*'//nnn//'+j'
        call put(z//'('//s//':'//s//'+w-1)=tile(:,'//str(h)//')')
      end do
      call put('end do')
      call put('end do')
      call put('end block')
      return
    end if
    if(n>1.and.n<=64)then
      call short_row(x,y,z,m,k,n,kindstr(i))
      return
    end if
    call put('block')
    call put('real('//kindstr(i)//') :: acc(0:15), tmp')
    call put('do r=0,'//str(m-1))
    if(cut>0)then
      call put('do j=0,'//str(cut-16)//',16')
      call put('acc=0')
      call put('do l=0,'//str(k-1))
      s='l*'//nnn//'+j'
      call put('acc=acc+'//x//'(r*'//kk//'+l)*'//y//'('//s//':'//s//'+15)')
      call put('end do')
      s='r*'//nnn//'+j'
      call put(z//'('//s//':'//s//'+15)=acc')
      call put('end do')
    end if
    if(n>cut)then
      call put('do j='//str(cut)//','//str(n-1))
      call put('tmp=0')
      call put('do l=0,'//str(k-1))
      call put('tmp=tmp+'//x//'(r*'//kk//'+l)*'//y//'(l*'//nnn//'+j)')
      call put('end do')
      call put(z//'(r*'//nnn//'+j)=tmp')
      call put('end do')
    end if
    call put('end do')
    call put('end block')
  end subroutine
  subroutine metal(i,s)
    integer,intent(in)::i
    character(*),intent(in)::s
    character(:),allocatable::params,fn,buf
    integer j
    fn='fx'//str(i);params='';buf=''
    do j=1,nl
      params=params//name(leaves(j))//','
      buf=buf//'call upload('//str(j)//','//name(leaves(j))//')'//new_line('a')
    end do
    write(gu,'(a)')'subroutine '//fn//'(i,'//params//name(i)//') bind(c)'
    write(gu,'(a)')'use iso_c_binding','implicit none','integer(c_int),value :: i'
    do j=1,nl
      write(gu,'(a)')'real(c_float) :: '//name(leaves(j))//'(0:*)'
    end do
    write(gu,'(a)')'real(c_float) :: '//name(i)//'(0:*)'
    call wrapped(gu,name(i)//'(i)='//s)
    write(gu,'(a)')'end subroutine'
    ng=ng+1;v(i)%gpu=.true.
    if(target=='gpu')call put("if(.not.metal_ready())error stop 'Metal required'")
    call put('if(metal_ready())then')
    if(nl>0)call put(buf)
    call put("call execute('"//fn//"',"//str(nl)//','//name(i)//')')
    call put('else')
  end subroutine
  subroutine array_math(i)
    integer,intent(in)::i
    integer::a,r,m,n
    character(:),allocatable::x,z,op,h,w,s
    a=v(i)%a;x=name(a);z=name(i);op=trim(v(i)%op);r=count(v(a)%d>0)
    n=v(a)%d(max(1,r));w=str(n);s=str(v(a)%n)
    select case(op)
    case('sigmoid')
      ! Materialize the argument once. This also avoids overflow for a large negative value.
      call put('block')
      call put('real('//kindstr(i)//') :: sx,se')
      if(r>0)then
        call put('do i=0,'//s//'-1')
        z=z//'(i)'
      end if
      call put('sx='//formula(a,i,'i'))
      call put('se=exp(-abs(sx))')
      call put(z//'=merge(1.0_'//kindstr(i)//',se,sx>=0)/(1.0_'//kindstr(i)//'+se)')
      if(r>0)call put('end do')
      call put('end block')
    case('minval','maxval')
      call put(z//'='//op//'('//x//')')
    case('argmin','argmax')
      ! Dimension 1 of flat row-major storage. MINLOC/MAXLOC positions start at one.
      call put(z//'=real('//op(4:)//'loc('//x//',dim=1)-1,8)')
    case('transpose')
      m=v(a)%d(r-1);h=str(m)
      call put('do l=0,'//s//'-1,'//str(m*n))
      call put('do i=0,'//h//'-1')
      call put('do j=0,'//w//'-1')
      call put(z//'(l+j*'//h//'+i)='//x//'(l+i*'//w//'+j)')
      call put('end do')
      call put('end do')
      call put('end do')
    case('softmax','log_softmax')
      call softmax_rows(op,x,z,s,w)
    case('variance','stddev','norm')
      call scaled_moment(op,x,z,s)
    end select
  end subroutine
  subroutine softmax_rows(op,x,z,s,w)
    character(*),intent(in)::op,x,z,s,w
      ! Compute each last-axis normalization in FP64; avoid exp(large) and log(0).
      call put('block')
      call put('real(8) :: peak, denom')
      call put('do i=0,'//s//'-1,'//w)
      call put('peak=real(maxval('//x//'(i:i+'//w//'-1)),8)')
      call put('denom=0')
      call put('do j=i,i+'//w//'-1')
      call put('denom=denom+exp(real('//x//'(j),8)-peak)')
      call put('end do')
      if(op=='log_softmax')call put('denom=log(denom)')
      call put('do j=i,i+'//w//'-1')
      if(op=='softmax')then
        call put(z//'(j)=exp(real('//x//'(j),8)-peak)/denom')
      else
        call put(z//'(j)=(real('//x//'(j),8)-peak)-denom')
      end if
      call put('end do')
      call put('end do')
      call put('end block')
  end subroutine
  subroutine scaled_moment(op,x,z,s)
    character(*),intent(in)::op,x,z,s
      ! A binary scale avoids overflow and leaves differences between nearby inputs intact.
      call put('block')
      call put('real(8) :: mag, shift, center, ss, diff')
      call put('mag=max(abs(real(minval('//x//'),8)),abs(real(maxval('//x//'),8)))')
      call put('if(mag==0)then')
      call put(z//'=0')
      call put('else')
      call put('mag=scale(0.5_8,exponent(mag))')
      call put('shift=0')
      call put('center=0')
      if(op/='norm')then
        call put('shift=real('//x//'(0),8)/mag')
        call put('do i=0,'//s//'-1')
        call put('center=center+(real('//x//'(i),8)/mag-shift)')
        call put('end do')
        call put('center=center/'//s)
      end if
      call put('ss=0')
      call put('do i=0,'//s//'-1')
      call put('diff=(real('//x//'(i),8)/mag-shift)-center')
      call put('ss=ss+diff*diff')
      call put('end do')
      if(op/='norm')call put('ss=ss/'//s)
      if(op=='variance')then
        call put(z//'=(mag*sqrt(ss))**2')
      else
        call put(z//'=mag*sqrt(ss)')
      end if
      call put('end if')
      call put('end block')
  end subroutine
  include 'count_emit.inc'
  include 'checked_product.inc'
  subroutine generate_node(i)
    integer,intent(in)::i
    integer::a,b,j,k
    character(:),allocatable::z,x,y,s,op
    z=name(i);a=v(i)%a;b=v(i)%b;op=trim(v(i)%op)
    ln=v(i)%origin;idx=1
    if(fixed_text(i)>=0)return
    if(op=='input'.or.op=='formal'.or.op=='nresult')return
    if(effect(i))return
    if(index(op,'tensor_')==1)then
      call emit_dynamic(i);return
    end if
    if(is_store(i).or.is_store(a))then
      if(container_effect(i))return
    end if
    if(is_text(i).or.is_text(a).or.op=='writefile')then
      if(text_effect(i))return
    end if
    if(v(i)%d(1)>0.and.i/=outid)then
      s='allocate('//z//'(0:'//str(v(i)%n-1)//'))'
      if(flow)s='if(.not.allocated('//z//'))'//s
      call put(s)
    end if
    eligible=.true.;nl=0;ops=0;map_h=0;map_w=0;period=0
    select case(op)
    case('native_bytes')
      call put('call fpp_bytes_copy('//name(a)//','//index_arg(b,location(i))//','//location(i)//','//z//')')
    case('null_ptr')
      call put(z//'=c_null_ptr')
    case('is_null')
      call put(z//'=merge(0._8,1._8,c_associated('//name(a)//'))')
    case('deferred')
      return
    case('fp_probe','fp_bits','fp_from_bits','fma')
      call emit_ieee(i)
    case('result_ok','result_err')
      call build_result(i)
    case('try_value')
      call try_value(i)
    case('fnvalue')
      call emit_function_value(i)
    case('invoke_fn')
      call emit_indirect(i)
    case('construct')
      call construct_record(i)
    case('enum')
      call put(z//'='//str(int(v(i)%ival)))
    case('member')
      if(aux(i)==3.and.records(record_key-v(a)%ty)%is_result)then
        call put('if('//name(a)//'%field1==0)call fpp_error("value of failed Result",'//location(i)//')')
      end if
      s=name(a)//'%field'//str(aux(i))
      if(is_store(i))then
        call put('call store_copy('//s//','//z//','//location(i)//')')
      else
        call put(z//'='//s)
      end if
    case('call')
      call call_native(i)
    case('result')
      ! Allocated above. Each reachable return writes before leaving its block.
      return
    case('iterator')
      if(v(i)%ty==8)then
        call put(z//'=int(ri'//local_number(aux(i))//',8)')
      else
        call put(z//'=real(ri'//local_number(aux(i))//',8)')
      end if
    case('carry','copy')
      call write_value(i,a)
    case('join')
      call put('if('//ref(aux(i))//'/=0)then')
      call write_value(i,a)
      call put('else')
      call write_value(i,b)
      call put('end if')
    case('section')
      s=str(int(v(i)%x))
      if(b>0)s='int('//ref(b)//')'
      x=affine_index('i',v(i)%d(:size(v(i)%stride)),v(i)%stride)
      call put('do i=0,'//str(v(i)%n-1))
      call put(z//'(i)='//name(a)//'('//s//'+'//x//')')
      call put('end do')
    case('slice')
      call put(z//'='//name(a)//'('//str(int(v(i)%x))//':'//str(int(v(i)%x)+v(i)%n-1)//')')
    case('monotime')
      call put('block')
      call put('integer(8) :: ticks,frequency')
      call put('call system_clock(ticks,frequency)')
      call put('if(frequency<=0)call fpp_error("missing monotonic clock",'//location(i)//')')
      call put(z//'=real(ticks,8)/real(frequency,8)')
      call put('end block')
    case('argc')
      call put(z//'=command_argument_count()')
    case('arg','int_arg')
      s=str(int(v(i)%x))
      if(a>0)call put('if(command_argument_count()>='//s//')then')
      if(op=='int_arg')then
        call put(z//'=decimal_i(path_arg('//s//'),8,'//location(i)//')')
      else
        call put(z//'=numeric(path_arg('//s//'))')
      end if
      if(a>0)then
        call put('else')
        call put(z//'='//ref(a))
        call put('end if')
      end if
    case('csv')
      if(a>0)call put('call check_path('//filepath(i)//','//location(i)//')')
      call put('block')
      call put('real(8),allocatable::data(:)')
      call put('allocate(data(0:'//str(v(i)%n-1)//'))')
      call put('call read_table('//filepath(i)//',data,'//str(v(i)%d(2))//')')
      if(v(i)%prec==4)call put('if(any(abs(data)>huge(1.0)))call fpp_error("FP32 conversion overflow",'//location(i)//')')
      call put(z//'=data')
      call put('end block')
    case('list')
      k=a
      do j=v(i)%d(1)-1,0,-1
        if(v(v(k)%b)%d(1)>0)then
          b=v(v(k)%b)%n
          call put(z//'('//str(j*b)//':'//str((j+1)*b-1)//')='//name(v(k)%b))
        else
          s=formula(v(k)%b,i,'0')
          call put(z//'('//str(j)//')='//s)
        end if
        k=v(k)%a
      end do
    case('index')
      call put(z//'='//ref(a))
      if(array_preview)then
        call put('if('//z//'/=aint('//z//'))call fpp_error("fractional index",'//location(i)//')')
        call put('if('//z//'<0)'//z//'='//z//'+'//str(int(v(i)%x)))
      end if
      call put('if(ibits(transfer(real('//z//',8),0_8),52,11)==2047)call fpp_error("non-finite index",'//location(i)//')')
      call put('if('//z//'<0.or.'//z//'>='//str(int(v(i)%x))//'.or.'//z//'/=aint('//z//'))'// &
        'call fpp_error("index out of bounds",'//location(i)//')')
    case('at')
      if(b>0)then
        call put(z//'='//name(a)//'(int('//ref(b)//'))')
      else
        call put(z//'='//name(a)//'('//str(int(v(i)%x))//')')
      end if
    case('transpose','softmax','log_softmax','variance','stddev','norm','sigmoid', &
         'argmin','argmax','minval','maxval')
      call array_math(i)
    case('xor_guarded')
      s=name(a)//','//name(b)//','//z//','//str(v(a)%d(1))//','//str(v(a)%d(2))//','//str(v(b)%d(2))
      call put('call fpp_xor_or_ordered('//s//')')
    case('walsh_kernel')
      call put(z//'='//name(a))
      call put('call fpp_walsh_rows('//z//','//str(v(a)%d(1))//','//str(v(i)%n/v(a)%d(1))//')')
    case('xor_kernel')
      s=name(a)//','//name(b)//','//z//','//str(v(a)%d(1))//','//str(v(i)%n/v(a)%d(1))
      call put('call fpp_xor_kernel('//s//')')
    case('seven')
      call seven_node(i,a,b)
    case('matmul')
      if(sme_host)then
        if(sme_code(i)>0)then
          call put('call fppsme'//str(sme_code(i))//'('//name(sme_src(i))//','//name(b)//','//z//')')
          return
        end if
      end if
      if(count(v(a)%d>0)>=2.and.count(v(b)%d>0)<=2)then
        call mat(i)
      else
        call batch_mat(i)
      end if
    case('isum')
      call put(z//'=0_8')
      call put('do i=0,'//str(v(a)%n-1))
      if(v(i)%ty>16)then
        call put(z//'=checked_u(1,'//z//','//name(a)//'(i),8,'//location(i)//')')
      else
        call put(z//'=checked_i(1,'//z//',int('//name(a)//'(i),8),8,'//location(i)//')')
      end if
      call put('end do')
    case('sum','mean','dot')
      x=formula(a,i,'i')
      if(b>0)then
        y=formula(b,i,'i');x='('//x//'*'//y//')'
      end if
      call put(z//'=0')
      call put('do i=0,'//str(v(a)%n-1))
      call put(z//'='//z//'+'//x)
      call put('end do')
      if(op=='mean')call put(z//'='//z//'/'//str(v(a)%n))
    case default
      call emit_map(i,z)
    end select
  end subroutine
  subroutine lifetimes(first,next_id)
    ! Move use sites through inline expressions to the loop that actually reads them.
    integer,intent(out)::first(:),next_id(:)
    integer::i,j,a,b
    integer,allocatable::last(:)
    allocate(last(nn))
    last=0;first=0;next_id=0
    do i=1,nv
      last(views(i))=nn+1
    end do
    if(outid>0)last(outid)=nn+1
    do i=nn,1,-1
      if(.not.v(i)%live)cycle
      j=merge(i,last(i),v(i)%material)
      a=v(i)%a;b=v(i)%b
      if(a>0)last(a)=max(last(a),j)
      if(b>0)last(b)=max(last(b),j)
      if(.not.v(i)%material.or.v(i)%d(1)==0.or.v(i)%op=='input')cycle
      j=last(i)
      if(j<=i.or.j>nn)cycle
      next_id(i)=first(j);first(j)=i
    end do
  end subroutine
  subroutine plan_trig()
    logical have_sin,have_cos
    integer j
    split_trig=.false.
    if(library.or.target/='cpu')return
    have_sin=.false.;have_cos=.false.
    do j=1,nn
      if(.not.v(j)%live)cycle
      select case(v(j)%op)
      case('sin')
        have_sin=.true.
      case('cos')
        have_cos=.true.
      case('tensor_unary')
        if(text_of(j)%text=='sin')have_sin=.true.
        if(text_of(j)%text=='cos')have_cos=.true.
      end select
    end do
    split_trig=have_cos.and.have_sin
  end subroutine
  subroutine plan_reads()
    ! A formal has intent(in) and no external aliases can mutate it.
    ! Read-only clones and fields of a formal can be addressed in place.
    ! An observable capacity, any write, or a loop update keeps the copy.
    integer j,k
    if(allocated(read_only))deallocate(read_only)
    if(session.or.nproc==0)return
    allocate(read_only(0:nn));read_only=.false.
    do j=main_end+1,nn
      k=v(j)%a
      select case(v(j)%op)
      case('member','clone','tensor_clone')
        if(k>0)then
          if(v(k)%op=='formal')then
            read_only(j)=is_store(j).or.is_dynamic(j)
            if(is_text(j).and.v(j)%op=='member')read_only(j)=.true.
            ! Never elide an access check for a failed Result.
            if(is_record(k))then
              if(records(record_key-v(k)%ty)%is_result.and.aux(j)==3)read_only(j)=.false.
            end if
          end if
        end if
      case('put_item','push_item','clear_store','reserve','add_key','remove','discard','capacity','tensor_put')
        read_only(k)=.false.
      case('setret','update')
        read_only(v(j)%b)=.false.
      end select
    end do
    do j=main_end+1,nn
      if(read_only(j))v(j)%material=.false.
    end do
  end subroutine
  subroutine emit(host,device)
    character(*),intent(in)::host,device
    integer::j,k
    logical interop_host
    integer,allocatable::first(:),next_id(:)
    character(:),allocatable::params
    ng=0
    interop_host=uses_ffi.and.target=='cpu'.and..not.separate.and..not.export_module
    call plan_reads()
    call plan_trig()
    call plan_text_constants()
    call plan_text_joins()
    call plan_destinations()
    call plan_checked_products()
    call plan_bodies()
    open(newunit=gu,file=device,status='replace')
    if(separate)then
      open(newunit=unit,file=host//'.api.f90',status='replace')
      call put('module fpp_api')
    else
      open(newunit=unit,file=host,status='replace')
    end if
    if(library)then
      params=''
      do j=1,nin
        params=params//name(inputs(j))//','
      end do
      call put('subroutine fplus('//params//name(outid)//') bind(c)')
    else if(interop_host)then
      call put('module fpp_interop_host')
    else if(export_module)then
      if(.not.any(procs(:nproc)%exposed))call fail('library needs an unsafe export declaration')
      call put('module fpp_shared')
    else if(.not.separate)then
      call put('program fplus')
      if(target/='cpu')call put('use fplus_metal')
    end if
    if(uses_ffi.or.system_mode)call put('use iso_c_binding')
    call put('implicit none')
    if(any(v(:nn)%ty<0).or.nrecords>0.or.session)call put('integer,parameter :: fpp_text_max='//str(text_cap))
    if(any(v(:nn)%ty<=-11).or.nrecords>0)then
      call put('integer,parameter :: fpp_container_max='//str(container_cap))
      call runtime_part('containers_decl.inc')
    end if
    if(uses_tensor)then
      call put('integer,parameter :: fpp_tensor_max='//str(limit))
      call put('logical,parameter :: array_preview='//merge('.true. ','.false.',array_preview))
      call runtime_part('tensor_decl.inc')
    end if
    call record_declarations()
    call trace_declarations()
    call observer_declarations()
    if(sme_host)then
      call put('interface')
      do j=1,nn
        if(sme_code(j)/=j)cycle
        if(v(j)%op=='seven')then
          call put('function fppsme'//str(j)//'(a,b,c,la,lb,lc,inc) result(rc) bind(c)')
          call put('use iso_c_binding, only:c_float,c_int')
          call put('integer(c_int),value :: la,lb,lc,inc')
          call put('integer(c_int) :: rc')
          call put('real(c_float),intent(in)::a(*),b(*)')
          call put('real(c_float),intent(inout)::c(*)')
          call put('end function')
          cycle
        end if
        call put('subroutine fppsme'//str(j)//'(a,b,c) bind(c)')
        call put('use iso_c_binding, only:c_float')
        call put('real(c_float),intent(in)::a(*),b(*)')
        call put('real(c_float),intent(out)::c(*)')
        call put('end subroutine')
      end do
      call put('end interface')
    end if
    if(export_module)then
      call io_helpers()
      call procedure_bodies()
      call matrix_helpers()
      call put('end module fpp_shared')
      close(unit);close(gu)
      return
    end if
    if(interop_host)then
      ! Callbacks must be module procedures so their addresses remain valid
      ! without an executable stack on targets with strict stack protection.
      call io_helpers()
      call procedure_bodies()
      call matrix_helpers()
      call put('end module fpp_interop_host')
      call put('program fplus')
      call put('use fpp_interop_host')
      call put('implicit none')
      current_first=1
    end if
    if(separate)call emit_units(host)
    call put('integer :: i,j,l,r')
    do j=1,main_end
      if(v(j)%material)call declare(j)
    end do
    call trace_local()
    call trace_connect()
    call observer_open()
    allocate(first(nn),next_id(nn));first=0
    if(.not.flow)call lifetimes(first,next_id)
    if(session.and.frame_id>0)call checkpoint(prev_frame,frame_id,.false.)
    do j=past_nodes+1,main_end
      if(v(j)%material)call generate(j)
      k=first(j)
      do while(k>0)
        call put('deallocate('//name(k)//')')
        k=next_id(k)
      end do
    end do
    if(profiling)call put('call fpp_profile_end()')
    if(session.and.save_frame)call checkpoint(next_frame,frame_id+1,.true.)
    if(target=='gpu'.and.ng==0)call fail('no eligible FP32 elementwise kernel')
    if(separate.or.interop_host)then
      call put('end program fplus')
      close(unit);close(gu);return
    end if
    if(.not.library)then
      call io_helpers()
      call procedure_bodies()
    else if(any(use_seven).or.any(use_dense_leaf).or.any(v(:nn)%op=='xor_kernel'.or.v(:nn)%op=='walsh_kernel'))then
      call put('contains')
    end if
    call matrix_helpers()
    call put('end')
    close(unit);close(gu)
  end subroutine
  subroutine matrix_helpers()
    if(any(v(:nn)%op=='xor_kernel'.or.v(:nn)%op=='walsh_kernel'.or.v(:nn)%op=='tensor_walsh'.or. &
        v(:nn)%op=='tensor_xor'.or.v(:nn)%op=='xor_guarded'.or.v(:nn)%op=='tensor_xor_ok'.or. &
        v(:nn)%op=='tensor_guarded'))call runtime_part('walsh_kernel.inc')
    if(any(v(:nn)%op=='xor_guarded'.or.v(:nn)%op=='tensor_xor_ok'.or. &
        v(:nn)%op=='tensor_guarded'))call runtime_part('xor_guard.inc')
    if(any(use_seven).or.any(use_dense_leaf))call seven_helpers()
  end subroutine
end module
