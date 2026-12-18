module lower
  use tree
  implicit none
  integer::unit,gu,ng,leaves(16),nl,ops
  logical::eligible
contains
  include 'effects.inc'
  function name(i)result(s)
    integer,intent(in)::i
    character(:),allocatable::s
    s='z'//str(i)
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
        write(buf,'(es26.17e3)')v(i)%x
      else
        write(buf,'(g0.9)')real(v(i)%x)
      end if
      s='('//trim(adjustl(buf))//'_'//kindstr(i)//')'
    end if
  end function
  subroutine put(s)
    character(*),intent(in)::s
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
  recursive subroutine mark(i,force)
    integer,intent(in)::i
    logical,intent(in)::force
    logical::barrier
    if(i==0)return
    v(i)%refs=v(i)%refs+1
    if(v(i)%op/='const'.and.v(i)%op/='item')then
      if(force.or.v(i)%refs>1)v(i)%material=.true.
    end if
    if(v(i)%live)return
    v(i)%live=.true.
    barrier=.false.
    select case(v(i)%op)
    case('transpose','softmax','log_softmax','variance','stddev','norm','sigmoid', &
         'argmin','argmax','minval','maxval')
      v(i)%material=.true.
      barrier=.true.
    case('display','label','assertion','branch','otherwise','endbranch','loopstart','loopguard','loopend','update','save', &
         'csv','arg','argc','join','carry','copy','slice','index')
      barrier=.true.
      v(i)%material=.true.
    case('matmul','at','list','item')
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
      do j=1,nin
        if(.not.v(inputs(j))%live)call fail('unused kernel input')
      end do
    else
      do j=1,nv
        call mark(views(j),.true.)
      end do
    end if
    ! Bound the size of one fused expression, including long chains of unique nodes.
    do i=1,nn
      if(.not.v(i)%live)cycle
      if(v(i)%depth>1.and.mod(v(i)%depth,12)==0.and.v(i)%op/='item')v(i)%material=.true.
    end do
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
    if(a>0)x=formula(a,root,ix)
    if(b>0)y=formula(b,root,ix)
    ops=ops+1
    select case(op)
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
      s=op//'(real('//x//','//p//'))'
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
    select case(v(i)%op)
    case('display','label','assertion','branch','otherwise','endbranch','loopstart','loopguard','loopend','update','save')
      return
    end select
    attr='';d=''
    if(i==outid.or.v(i)%op=='input')then
      attr=',intent(in)'
      if(i==outid)attr=',intent(out)'
      if(v(i)%d(1)>0)d='(0:'//str(v(i)%n-1)//')'
    else if(v(i)%d(1)>0)then
      d='(:)';attr=',allocatable'
    end if
    s='real('//kindstr(i)//')'//attr//' :: '//name(i)//d
    call put(s)
  end subroutine
  subroutine mat(i)
    integer,intent(in)::i
    integer::a,b,m,n,k,cut,h,rows,width
    character(:),allocatable::x,y,z,nnn,kk,s
    a=v(i)%a;b=v(i)%b;m=v(a)%d(1);k=v(a)%d(2);n=max(1,v(b)%d(2))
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
    case('variance','stddev','norm')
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
    end select
  end subroutine
  subroutine generate(i)
    integer,intent(in)::i
    integer::a,b,j,k
    character(:),allocatable::z,x,y,s,op
    z=name(i);a=v(i)%a;b=v(i)%b;op=trim(v(i)%op)
    ln=v(i)%origin;idx=1
    if(op=='input')return
    if(effect(i))return
    if(v(i)%d(1)>0.and.i/=outid)then
      s='allocate('//z//'(0:'//str(v(i)%n-1)//'))'
      if(flow)s='if(.not.allocated('//z//'))'//s
      call put(s)
    end if
    eligible=.true.;nl=0;ops=0
    select case(op)
    case('carry','copy')
      call put(z//'='//ref(a))
    case('join')
      call put('if('//ref(aux(i))//'/=0)then')
      call put(z//'='//ref(a))
      call put('else')
      call put(z//'='//ref(b))
      call put('end if')
    case('slice')
      call put(z//'='//name(a)//'('//str(int(v(i)%x))//':'//str(int(v(i)%x)+v(i)%n-1)//')')
    case('argc')
      call put(z//'=command_argument_count()')
    case('arg')
      s=str(int(v(i)%x))
      if(a>0)call put('if(command_argument_count()>='//s//')then')
      call put(z//'=numeric(path_arg('//s//'))')
      if(a>0)then
        call put('else')
        call put(z//'='//ref(a))
        call put('end if')
      end if
    case('csv')
      call put('block')
      call put('real(8),allocatable::data(:)')
      call put('allocate(data(0:'//str(v(i)%n-1)//'))')
      call put('call read_table('//filepath(i)//',data,'//str(v(i)%d(2))//')')
      if(v(i)%prec==4)call put('if(any(abs(data)>huge(1.0)))error stop "FP32 conversion overflow"')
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
      call put('if(.not.ieee_is_finite('//z//'))error stop "non-finite index"')
      call put('if('//z//'<0.or.'//z//'>='//str(int(v(i)%x))//'.or.'//z//'/=aint('//z//'))error stop "index out of bounds"')
    case('at')
      if(b>0)then
        call put(z//'='//name(a)//'(int('//ref(b)//'))')
      else
        call put(z//'='//name(a)//'('//str(int(v(i)%x))//')')
      end if
    case('transpose','softmax','log_softmax','variance','stddev','norm','sigmoid', &
         'argmin','argmax','minval','maxval')
      call array_math(i)
    case('matmul')
      call mat(i)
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
      s=formula(i,i,'i')
      if(len(s)>3600)call fail('fused expression too wide')
      if(v(i)%d(1)>0)then
        if(eligible.and.ops>0.and..not.library)then
          if(target=='gpu'.or.(target=='auto'.and.v(i)%n>=1048576.and.ops>=4))call metal(i,s)
        end if
        call put('do i=0,'//str(v(i)%n-1))
        call put(z//'(i)='//s)
        call put('end do')
        if(v(i)%gpu)call put('end if')
      else
        call put(z//'='//s)
      end if
    end select
  end subroutine
  subroutine lifetimes(first,next_id)
    ! Move use sites through inline expressions to the loop that actually reads them.
    integer,intent(out)::first(:),next_id(:)
    integer::i,j,a,b,last(cap)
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
  subroutine emit(host,device)
    character(*),intent(in)::host,device
    integer::j,k,first(cap),next_id(cap)
    character(:),allocatable::params
    ng=0
    open(newunit=unit,file=host,status='replace')
    open(newunit=gu,file=device,status='replace')
    if(library)then
      params=''
      do j=1,nin
        params=params//name(inputs(j))//','
      end do
      call put('subroutine fplus('//params//name(outid)//') bind(c)')
    else
      call put('program fplus')
      if(target/='cpu')call put('use fplus_metal')
    end if
    if(.not.library)call put('use ieee_arithmetic')
    call put('implicit none')
    call put('integer :: i,j,l,r')
    do j=1,nn
      if(v(j)%material)call declare(j)
    end do
    first=0
    if(.not.flow)call lifetimes(first,next_id)
    do j=1,nn
      if(v(j)%material)call generate(j)
      k=first(j)
      do while(k>0)
        call put('deallocate('//name(k)//')')
        k=next_id(k)
      end do
    end do
    if(target=='gpu'.and.ng==0)call fail('no eligible FP32 elementwise kernel')
    if(.not.library)call io_helpers()
    call put('end')
    close(unit);close(gu)
  end subroutine
end module
