  ! Materialize immutable text once. Conservatively leave non-ASCII literals
  ! on the validated runtime path. The REPL must restore writable snapshots.
  subroutine plan_text_constants()
    integer i,j,a,b
    if(allocated(fixed_text))deallocate(fixed_text)
    allocate(fixed_text(0:nn));fixed_text=-1
    if(session.or.library)return
    do i=1,nn
      if(.not.v(i)%material)cycle
      a=v(i)%a;b=v(i)%b
      select case(v(i)%op)
      case('text')
        if(len(text_of(i)%text)>min(2048,text_cap))cycle
        do j=1,len(text_of(i)%text)
          if(iachar(text_of(i)%text(j:j))<32.or.iachar(text_of(i)%text(j:j))>126)exit
        end do
        if(j>len(text_of(i)%text))fixed_text(i)=len(text_of(i)%text)
      case('chr')
        if(v(a)%op=='const'.and.v(a)%prec==0.and.v(a)%x>=0.and.v(a)%x<=127)fixed_text(i)=1
      case('concat')
        if(fixed_text(a)<0.or.fixed_text(b)<0)cycle
        if(fixed_text(a)+fixed_text(b)>min(4096,text_cap))cycle
        fixed_text(i)=fixed_text(a)+fixed_text(b)
      case('bytes','str')
        if(is_text(a))fixed_text(i)=fixed_text(a)
      end select
    end do
  end subroutine
  subroutine define_constant_text(i)
    integer,intent(in)::i
    character(:),allocatable::s
    select case(v(i)%op)
    case('text')
      s=fstring(text_of(i)%text)
    case('chr')
      s='achar('//str(int(v(v(i)%a)%x))//')'
    case('concat')
      s=name(v(i)%a)//'//'//name(v(i)%b)
    case('bytes','str')
      s=name(v(i)%a)
    end select
    call put('character('//str(fixed_text(i))//'),parameter :: '//name(i)//'='//s)
  end subroutine

  subroutine plan_text_joins()
    ! Merge a left-associated chain only within one statement. Do not move
    ! a checked addition past an effect or a possible exception.
    integer i,j,child,depth,parent
    if(session.or.library)return
    do i=nn,1,-1
      if(.not.v(i)%material.or.v(i)%op/='concat'.or.fixed_text(i)>=0)cycle
      parent=i
      do depth=1,14
        child=v(parent)%a
        if(v(child)%op/='concat'.or.fixed_text(child)>=0)exit
        if(v(child)%refs/=1.or.v(child)%origin/=v(i)%origin)exit
        if(parent-child>32)exit
        do j=child+1,parent-1
          if(v(j)%material.and.fixed_text(j)<0)exit
        end do
        if(j/=parent)exit
        v(child)%material=.false.
        parent=child
      end do
    end do
  end subroutine
  subroutine emit_text_join(i)
    integer,intent(in)::i
    integer args(16),j,n,k
    character(:),allocatable::s,x,z
    z=name(i);n=0;k=i
    do
      n=n+1;args(n)=v(k)%b
      k=v(k)%a
      if(v(k)%material)exit
    end do
    n=n+1;args(n)=k
    if(n==2)then
      call put('call join_text('//name(args(2))//','//name(args(1))//','//location(i)//','//z//')')
      return
    end if
    s='0_8'
    do j=n,1,-1
      s=s//'+len('//name(args(j))//',kind=8)'
    end do
    call put('block')
    call put('integer(8) :: size_bytes, offset')
    call put('integer :: rc')
    call put('size_bytes='//s)
    call put('if(size_bytes>fpp_text_max)call fpp_error("text byte limit",'//location(i)//')')
    call put('if(allocated('//z//'))then')
    call put('if(len('//z//')/=size_bytes)deallocate('//z//')')
    call put('end if')
    call put('if(.not.allocated('//z//'))then')
    call put('allocate(character(size_bytes)::'//z//',stat=rc)')
    call put('if(rc/=0)call fpp_error("text allocation",'//location(i)//')')
    call put('end if')
    call put('offset=0')
    do j=n,1,-1
      x=name(args(j))
      call put(z//'(offset+1:offset+len('//x//'))='//x)
      call put('offset=offset+len('//x//')')
    end do
    call put('end block')
  end subroutine
