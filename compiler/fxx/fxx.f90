! F++ prototype. No shell or expression evaluation. Lower a .fxx file to free form Fortran.
program fxx
  use iso_fortran_env, only: error_unit, output_unit, iostat_end, iostat_eor
  implicit none
  integer, parameter :: max_args=16, max_id=63, max_line=4096
  character(*), parameter :: alpha='abcdefghijklmnopqrstuvwxyz', digits='0123456789'
  type line
    character(:), allocatable :: text
    integer :: pos
  end type
  type pattern
    character(max_id) :: id='', key(max_args)='', constraint(max_args)=''
    integer :: n=0, first=0, last=0, uses=0
  end type
  type(line), allocatable :: lines(:),more(:)
  type(pattern), allocatable :: bank(:)
  character(max_id), allocatable :: emitted(:)
  character(:), allocatable :: path,rest,action,tag,token,buf
  character(max_line+1) :: raw
  integer :: n,nt,ne,i,j,k,u,tmp,rc,got,at,active
  if(command_argument_count()/=1)then
    write(error_unit,'(a)') 'usage: fxx source.fxx > generated.f90'
    stop 2
  end if
  call get_command_argument(1,length=n)
  allocate(character(n)::path)
  call get_command_argument(1,path)
  at=0
  open(newunit=u,file=path,status='old',action='read',iostat=rc)
  if(rc/=0)call fail('cannot open input')
  n=0
  allocate(lines(128))
  do
    read(u,'(a)',advance='no',iostat=rc,size=got) raw
    if(rc==iostat_end)exit
    at=n+1
    if(rc==0)call fail('line longer than 4096 bytes')
    if(rc/=iostat_eor)call fail('input read failed')
    if(n==size(lines))then
      allocate(more(2*n));more(:n)=lines
      call move_alloc(more,lines)
    end if
    n=n+1
    lines(n)%text=trim(raw(:got))
    lines(n)%pos=n
  end do
  close(u)
  allocate(bank(n),emitted(n))
  open(newunit=tmp,status='scratch',action='readwrite',form='formatted')
  active=0; nt=0; ne=0
  do i=1,n
    at=i
    rest=adjustl(lines(i)%text)
    do while(index(rest,achar(9))==1)
      rest=adjustl(rest(2:))
    end do
    if(index(lower(rest),'!$fxx')/=1)then
      if(active==0)write(tmp,'(a)') lines(i)%text
      cycle
    end if
    rest=lower(rest(6:))
    if(scan(rest,' '//achar(9))/=1)call fail('expected space after !$fxx')
    j=index(rest,'!')
    if(j>0)rest=rest(:j-1)
    action=word()
    select case(action)
    case('template')
      if(active/=0)call fail('nested template')
      tag=word()
      if(any(bank(:nt)%id==tag))call fail('duplicate template '//tag)
      nt=nt+1;active=nt
      bank(nt)%id=tag;bank(nt)%first=i+1
      call expect('<')
      do
        token=word()
        select case(token)
        case('real','integer','number','int','type')
        case default
          call fail('unknown constraint '//token)
        end select
        tag=word()
        k=bank(nt)%n
        if(k>=max_args)call fail('at most 16 parameters')
        if(tag=='name'.or.index(tag,'kind_')==1)call fail('reserved name '//tag)
        if(any(bank(nt)%key(:k)==tag))call fail('duplicate parameter '//tag)
        bank(nt)%n=k+1
        bank(nt)%key(k+1)=tag
        bank(nt)%constraint(k+1)=token
        if(take('>'))exit
        call expect(',')
      end do
    case('end')
      if(active==0)call fail('end without template')
      if(i==bank(active)%first)call fail('empty template')
      bank(active)%last=i-1
      active=0
    case('instantiate')
      if(active/=0)call fail('instantiate inside template')
      tag=word()
      do j=1,nt
        if(bank(j)%id==tag)exit
      end do
      if(j>nt)call fail('undefined template '//tag)
      call expand(bank(j))
    case default
      call fail('unknown directive '//action)
    end select
    call spaces()
    if(len(rest)>0)call fail('unexpected text '//rest)
  end do
  if(active/=0)call fail('missing !$fxx end')
  do i=1,nt
    at=bank(i)%first-1
    if(bank(i)%uses==0)call fail('template never instantiated: '//trim(bank(i)%id))
  end do
  ! No partial source on a bad template.
  rewind(tmp)
  do
    read(tmp,'(a)',iostat=rc)raw
    if(rc==iostat_end)exit
    if(rc/=0)call fail('failed to read generated source')
    write(output_unit,'(a)') trim(raw)
  end do
  close(tmp)
contains
  subroutine fail(why)
    character(*) :: why
    write(error_unit,'(a,":",i0,": ",a)')path,at,why
    stop 1
  end subroutine
  pure function lower(s)result(r)
    character(*),intent(in)::s
    character(len(s))::r
    integer l,a
    r=s
    do l=1,len(s)
      a=iachar(s(l:l))
      if(a>=65.and.a<=90)r(l:l)=achar(a+32)
    end do
  end function
  subroutine spaces()
    integer l
    l=verify(rest,' '//achar(9))
    if(l==0)then
      rest=''
    else if(l>1)then
      rest=rest(l:)
    end if
  end subroutine
  logical function take(s)
    character(*)::s
    call spaces()
    take=index(rest,s)==1
    if(take)rest=rest(len(s)+1:)
  end function
  subroutine expect(s)
    character(*)::s
    if(.not.take(s))call fail('expected '//s)
  end subroutine
  function word()result(w)
    character(:),allocatable::w
    integer l
    call spaces()
    if(len(rest)==0)call fail('expected identifier')
    if(index(alpha,rest(1:1))==0)call fail('invalid identifier '//rest)
    l=verify(rest,alpha//digits//'_')
    if(l==0)l=len(rest)+1
    if(l-1>max_id)call fail('identifier exceeds 63 characters')
    w=rest(:l-1)
    rest=rest(l:)
  end function
  subroutine expand(t)
    type(pattern),intent(inout)::t
    character(80)::value(max_args),kindval(max_args)
    character(:),allocatable::v,alias,req,s,key,repl
    character q,c
    integer a,b,l,m,origin,num,ios
    logical used,iskind
    value='';kindval=''
    call expect('<')
    do a=1,t%n
      if(a>1)call expect(',')
      call spaces()
      req=trim(t%constraint(a))
      if(req=='int')then
        l=verify(rest,digits)
        if(l==0.or.l==1)call fail('expected positive integer for '//trim(t%key(a)))
        v=rest(:l-1);rest=rest(l:)
        read(v,*,iostat=ios)num
        if(ios/=0)call fail('integer out of range')
        if(num<=0)call fail('expected positive integer')
        write(value(a),'(i0)')num
      else
        v=word()
        select case(v)
        case('f32','f64')
          if(req=='integer')call fail('integer constraint failed')
          kindval(a)=merge('c_float ','c_double',v=='f32')
          value(a)='real('//trim(kindval(a))//')'
        case('i32','i64')
          if(req=='real')call fail('real constraint failed')
          kindval(a)=merge('c_int32_t','c_int64_t',v=='i32')
          value(a)='integer('//trim(kindval(a))//')'
        case default
          if(req/='type')call fail('unsupported '//req//' argument '//v)
          value(a)='type('//v//')'
        end select
      end if
    end do
    call expect('>')
    v=word()
    if(v/='as')call fail('expected as')
    alias=word()
    if(any(emitted(:ne)==alias))call fail('duplicate instance '//alias)
    ne=ne+1; emitted(ne)=alias;t%uses=t%uses+1
    used=.false.;origin=at
    write(tmp,'(a,i0)')'! F++ '//trim(t%id)//' -> '//alias//' at line ',at
    do m=t%first,t%last
      at=lines(m)%pos
      s=lines(m)%text
      q=' ';l=1;buf=''
      do while(l<=len(s))
        c=s(l:l)
        if(q/=' ')then
          if(c==q)q=' '
        else if(c=='!')then
          buf=buf//s(l:);exit
        else if(c=='"'.or.c=="'")then
          q=c
        else if(c=='@')then
          b=l+1
          do while(b<=len(s))
            if(index(alpha//digits//'_',lower(s(b:b)))==0)exit
            b=b+1
          end do
          key=lower(s(l+1:b-1))
          if(key=='name')then
            repl=alias;used=.true.
          else
            iskind=index(key,'kind_')==1
            if(iskind)key=key(6:)
            do a=1,t%n
              if(key==t%key(a))exit
            end do
            if(a>t%n)call fail('unknown placeholder '//s(l:b-1))
            repl=trim(value(a))
            if(iskind)repl=trim(kindval(a))
            if(len(repl)==0)call fail('no numeric kind for '//key)
          end if
          buf=buf//repl;l=b;cycle
        end if
        buf=buf//c;l=l+1
      end do
      if(q/=' ')call fail('unclosed or continued string literal in template')
      if(len(buf)>max_line)call fail('expanded line exceeds 4096 bytes')
      write(tmp,'(a)')buf
    end do
    at=origin
    if(.not.used)call fail('missing @name in template')
  end subroutine
end program
