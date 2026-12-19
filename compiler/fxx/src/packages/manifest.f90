module fpp_manifest
  use iso_fortran_env,only:error_unit,int64,iostat_end
  use fpp_digest
  implicit none
  integer,parameter::name_len=96,version_len=32,rule_len=128
  integer,parameter::max_packet=134217728,max_manifest=1048576
  character(*),parameter::letters='abcdefghijklmnopqrstuvwxyz',digits='0123456789',nl=achar(10)
  type requirement
    character(name_len)::name=''
    character(rule_len)::range=''
  end type
  type package
    character(name_len)::name='',license=''
    character(version_len)::tag=''
    integer :: version(3)=0
    character(64)::digest=''
    type(requirement),allocatable::requires(:)
    character(name_len),allocatable::modules(:)
    character(:),allocatable::path
  end type
contains
  subroutine reject(reason)
    character(*),intent(in)::reason
    write(error_unit,'(2a)')'fpp package error — ',trim(reason)
    stop 1,quiet=.true.
  end subroutine
  function read_file(path,limit)result(data)
    character(*),intent(in)::path
    integer,intent(in),optional::limit
    character(:),allocatable::data
    integer unit,rc,cap
    integer(int64) bytes
    cap=max_packet
    if(present(limit))cap=limit
    open(newunit=unit,file=path,access='stream',form='unformatted',status='old',action='read',iostat=rc)
    if(rc/=0)call reject('cannot read '//path)
    inquire(unit=unit,size=bytes,iostat=rc)
    if(rc/=0.or.bytes<0.or.bytes>cap)call reject('invalid file length for '//path)
    allocate(character(bytes)::data,stat=rc)
    if(rc/=0)call reject('out of memory')
    if(bytes/=0)read(unit,iostat=rc)data
    if(rc/=0)call reject('short read for '//path)
    close(unit,iostat=rc)
    if(rc/=0)call reject('cannot close '//path)
  end function
  subroutine write_file(path,data)
    character(*),intent(in)::path,data
    integer unit,rc
    open(newunit=unit,file=path,access='stream',form='unformatted',status='new',action='write',iostat=rc)
    if(rc/=0)call reject('cannot create fresh file '//path)
    write(unit,iostat=rc)data
    if(rc/=0)call reject('write failed '//path)
    close(unit,iostat=rc)
    if(rc/=0)call reject('cannot close '//path)
  end subroutine
  function next_line(data,position)result(line)
    character(*),intent(in)::data
    integer,intent(inout)::position
    character(:),allocatable::line
    integer n,i
    n=index(data(position:),nl)
    if(n==0)n=len(data)-position+2
    line=data(position:position+n-2)
    position=position+n
    i=len(line)
    if(i>0)then
      if(line(i:i)==achar(13))line=line(:i-1)
    end if
    if(index(line,achar(0))/=0)call reject('NUL in metadata')
  end function
  function word(line)result(token)
    character(:),allocatable,intent(inout)::line
    character(:),allocatable::token
    integer p
    character(*),parameter::sep=' '//achar(9)
    p=verify(line,sep)
    if(p==0)then
      token='';line='';return
    end if
    line=line(p:)
    p=scan(line,sep)
    if(p==0)then
      token=line;line=''
    else
      token=line(:p-1);line=line(p:)
    end if
  end function
  subroutine end_line(line)
    character(:),allocatable,intent(inout)::line
    character(:),allocatable::extra
    extra=word(line)
    if(len(extra)>0)call reject('trailing token '//extra)
  end subroutine

  subroutine valid_name(name)
    character(*),intent(in)::name
    if(len(name)<1.or.len(name)>name_len)call reject('invalid identifier size')
    if(index(letters,name(1:1))==0.or.verify(name,letters//digits//'_')/=0)call reject('invalid identifier '//name)
  end subroutine

  function parse_version(tag) result(v)
    character(*),intent(in)::tag
    integer v(3),start,stop_at,j
    if(len(tag)<5.or.len(tag)>version_len)call reject('expected a numeric major.minor.patch')
    start=1
    do j=1,3
      stop_at=index(tag(start:),'.')
      if(j<3.and.stop_at==0)call reject('missing version component in '//tag)
      if(j==3.and.stop_at/=0)call reject('too many version components in '//tag)
      if(stop_at==0)stop_at=len(tag)-start+2
      stop_at=stop_at+start-1
      if(stop_at<=start.or.stop_at-start>9)call reject('invalid version component')
      if(verify(tag(start:stop_at-1),digits)/=0)call reject('nonnumeric version '//tag)
      if(stop_at-start>1.and.tag(start:start)=='0')call reject('leading zero in version '//tag)
      read(tag(start:stop_at-1),*)v(j)
      start=stop_at+1
    end do
  end function
  pure integer function compare(a,b)result(cmp)
    integer,intent(in)::a(3),b(3)
    integer i
    cmp=0
    do i=1,3
      if(a(i)==b(i))cycle
      cmp=merge(-1,1,a(i)<b(i))
      return
    end do
  end function
  logical function accepts(version,rule)result(ok)
    integer,intent(in)::version(3)
    character(*),intent(in)::rule
    character(:),allocatable::s,op,part
    integer a,b,ref(3),diff,j
    s=trim(rule)
    if(len(s)<1.or.len(s)>rule_len)call reject('invalid dependency constraint')
    ok=.true.
    if(s=='*')return
    a=1
    do
      b=index(s(a:),',')
      if(b==0)b=len(s)-a+2
      b=b+a-1
      if(a>=b)call reject('empty constraint in '//s)
      part=s(a:b-1)
      j=verify(part,'^~<>=')
      if(j==0)call reject('missing version in '//s)
      op=part(:j-1)
      ref=parse_version(part(j:))
      diff=compare(version,ref)
      select case(op)
      case('','=')
        ok=ok.and.diff==0
      case('<')
        ok=ok.and.diff<0
      case('<=')
        ok=ok.and.diff<=0
      case('>')
        ok=ok.and.diff>0
      case('>=')
        ok=ok.and.diff>=0
      case('~')
        ok=ok.and.diff>=0.and.all(version(:2)==ref(:2))
      case('^')
        j=1
        if(ref(1)==0)j=2
        if(ref(1)==0.and.ref(2)==0)j=3
        ok=ok.and.diff>=0.and.all(version(:j)==ref(:j))
      case default
        call reject('unsupported range operator '//op)
      end select
      if(b>len(s))exit
      a=b+1
    end do
  end function

  subroutine parse_manifest(text,p)
    character(*),intent(in)::text
    type(package),intent(out)::p
    character(:),allocatable::line,k,v,w
    integer at,j
    logical valid
    if(len(text)>max_manifest)call reject('manifest exceeds one MiB')
    allocate(p%requires(0),p%modules(0))
    at=1
    do while(at<=len(text))
      line=next_line(text,at)
      j=index(line,'#')
      if(j>0)line=line(:j-1)
      k=word(line)
      if(k=='')cycle
      v=word(line)
      if(len(v)==0)call reject('missing value after '//k)
      select case(k)
      case('package')
        if(p%name/='')call reject('duplicate package declaration')
        call valid_name(v)
        p%name=v;w=word(line)
        p%version=parse_version(w)
        p%tag=w
      case('license')
        if(p%license/='')call reject('duplicate license')
        if(len(v)>name_len.or.verify(v,letters//'ABCDEFGHIJKLMNOPQRSTUVWXYZ'//digits//'.-+')/=0) &
            call reject('expected one license identifier')
        p%license=v
      case('module')
        call valid_name(v)
        if(any(p%modules==v))call reject('duplicate module '//v)
        if(size(p%modules)>=4096)call reject('too many modules in package')
        p%modules=[character(name_len)::p%modules,v]
      case('require')
        call valid_name(v)
        if(any(p%requires%name==v))call reject('duplicate dependency '//v)
        if(size(p%requires)>=4096)call reject('too many direct dependencies')
        w=word(line)
        valid=accepts([0,0,0],w)
        p%requires=[p%requires,requirement(v,w)]
      case default
        call reject('unexpected manifest directive '//k)
      end select
      call end_line(line)
    end do
    if(p%name==''.or.p%license=='')call reject('package and license declarations are required')
    if(any(p%requires%name==p%name))call reject('self dependency in '//p%name)
  end subroutine
end module
