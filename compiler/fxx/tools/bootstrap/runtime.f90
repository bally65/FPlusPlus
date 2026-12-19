! Runtime for the bootstrap subset. Checked scalar operations, storage and I/O.
! No tokenizer, resolver, compiler process or shell invocation.
module seed_runtime
  implicit none
  ! A range stops before its upper bound. Widening the cursor permits
  ! one final step beyond either signed 64-bit endpoint.
  type :: fx_iterator
    integer(16) cursor,limit,step
  end type
contains
  function fx_range(first,last,step) result(state)
    integer(8),intent(in)::first,last,step
    type(fx_iterator) state
    if(step==0)error stop "zero step in range"
    state=fx_iterator(int(first,16),int(last,16),int(step,16))
  end function

  logical function fx_active(state)
    type(fx_iterator),intent(in)::state
    fx_active=merge(state%cursor<state%limit,state%cursor>state%limit,state%step>0)
  end function

  integer(8) function fx_take(state)result(next)
    type(fx_iterator),intent(inout)::state
    if(.not.fx_active(state))error stop "range exhausted"
    next=int(state%cursor,8)
    state%cursor=state%cursor+state%step
  end function

  function fx_abs(x) result(z)
    integer(8),intent(in)::x
    integer(8) z
    if(x==(-huge(x)-1_8))error stop "integer overflow"
    z=abs(x)
  end function

  function fx_math(kind,x,y) result(z)
    integer,intent(in)::kind
    integer(8),intent(in)::x,y
    integer(8) z
    integer(16) a,b,val
    a=x
    b=y
    select case(kind)
    case(1)
      val=a+b
    case(2)
      val=a-b
    case(3)
      val=a*b
    case(4,5)
      if(b==0)error stop "integer division by zero"
      val=modulo(a,b)
      if(kind==4)val=(a-val)/b
    case default
      error stop "unknown integer operation"
    end select
    if(val<(-huge(z)-1_16).or.val>huge(z))error stop "integer overflow"
    z=int(val,8)
  end function

  integer function fx_next(s,i,line) result(cp)
    character(*),intent(in)::s
    integer,intent(inout)::i
    integer,intent(in)::line
    integer first,k,extra,n,min_cp
    if(i<1.or.i>len(s))error stop "text index out of bounds"
    first=iachar(s(i:i));i=i+1
    select case(first)
    case(0:127)
      cp=first;return
    case(194:223)
      cp=first-192;extra=1;min_cp=128
    case(224:239)
      cp=first-224;extra=2;min_cp=2048
    case(240:244)
      cp=first-240;extra=3;min_cp=65536
    case default
      error stop "invalid UTF-8 leading byte"
    end select
    if(i+extra-1>len(s))error stop "truncated UTF-8"
    do k=1,extra
      n=iachar(s(i:i));i=i+1
      if(n<128.or.n>191)error stop "invalid UTF-8 continuation"
      cp=64*cp+n-128
    end do
    if(cp<min_cp.or.cp>1114111.or.(cp>=55296.and.cp<=57343))error stop "invalid Unicode scalar"
  end function
  integer(8) function fx_count(s,line) result(n)
    character(*),intent(in)::s
    integer,intent(in)::line
    integer i,cp
    i=1;n=0
    do while(i<=len(s))
      if(iachar(s(i:i))<128)then
        i=i+1
      else
        cp=fx_next(s,i,line)
      end if
      n=n+1
    end do
  end function
  subroutine fx_valid(s,line)
    character(*),intent(in)::s
    integer,intent(in)::line
    integer(8)n
    n=fx_count(s,line)
  end subroutine
  subroutine fx_encode(value,line,out)
    integer(8),intent(in)::value
    integer,intent(in)::line
    character(:),allocatable,intent(out)::out
    integer n
    if(value<0.or.value>1114111.or.(value>=55296.and.value<=57343))error stop "invalid Unicode scalar"
    n=int(value)
    if(n<128)then
      out=achar(n)
    else if(n<2048)then
      out=achar(192+n/64)//achar(128+mod(n,64))
    else if(n<65536)then
      out=achar(224+n/4096)//achar(128+mod(n/64,64))//achar(128+mod(n,64))
    else
      out=achar(240+n/262144)//achar(128+mod(n/4096,64))//achar(128+mod(n/64,64))//achar(128+mod(n,64))
    end if
  end subroutine
  integer(8) function fx_scalar(text,line)result(n)
    character(*),intent(in)::text
    integer,intent(in)::line
    integer i
    i=1;n=fx_next(text,i,line)
    if(i/=len(text)+1)error stop "expected one Unicode scalar"
  end function

  function fx_chr(code)result(c)
    integer(8),intent(in)::code
    character(:),allocatable::c
    call fx_encode(code,0,c)
  end function

  function fx_ord(c)result(code)
    character(*),intent(in)::c
    integer(8) code
    if(len(c)==0)error stop "expected one Unicode scalar"
    code=fx_scalar(c,0)
  end function

  integer(8) function fx_len(s)
    character(*),intent(in)::s
    fx_len=fx_count(s,0)
  end function

  integer(8) function fx_find(s,pattern)result(position)
    character(*),intent(in)::s,pattern
    integer offset
    offset=index(s,pattern)
    position=-1
    if(offset>0)position=fx_count(s(:offset-1),0)
  end function

  integer(8) function fx_int(s)result(value)
    character(*),intent(in)::s
    integer i,rc
    if(len(s)==0)error stop "expected integer argument"
    i=1
    if(s(1:1)=='-'.or.s(1:1)=='+')i=2
    if(i>len(s))error stop "expected integer argument"
    if(verify(s(i:),'0123456789')/=0)error stop "expected integer argument"
    read(s,*,iostat=rc)value
    if(rc/=0)error stop "integer argument out of range"
  end function

  subroutine fx_path(path)
    character(*),intent(in)::path
    if(len_trim(path)/=len(path).or.len(path)==0.or.index(path,achar(0))/=0)error stop "invalid filename"
  end subroutine

  function fx_arg(i) result(text)
    integer(8),intent(in)::i
    character(:),allocatable::text
    integer n,rc
    if(i<1.or.i>command_argument_count())error stop "missing argument"
    call get_command_argument(int(i),length=n)
    allocate(character(n)::text)
    call get_command_argument(int(i),text,status=rc)
    if(rc/=0)error stop "argument unavailable"
    call fx_valid(text,0)
  end function

  function fx_load(path)result(text)
    character(*),intent(in)::path
    character(:),allocatable::text
    integer u
    integer(8) bytes
    call fx_path(path)
    open(newunit=u,file=path,status="old",action="read",access="stream",form="unformatted")
    inquire(unit=u,size=bytes)
    if(bytes<0.or.bytes>67108864)error stop "invalid input size"
    allocate(character(bytes)::text)
    if(bytes/=0)read(u)text
    close(u)
  end function

  function fx_read(path)result(text)
    character(*),intent(in)::path
    character(:),allocatable::text
    text=fx_load(path)
    call fx_valid(text,0)
  end function

  function fx_decode(raw)result(text)
    character(*),intent(in)::raw
    character(:),allocatable::text
    call fx_valid(raw,0)
    text=raw
  end function

  function fx_join(a,b)result(out)
    character(*),intent(in)::a,b
    character(:),allocatable::out
    if(len(a,kind=8)+len(b,kind=8)>67108864)error stop "text byte limit"
    out=a//b
  end function

  function fx_byte(n)result(raw)
    integer(8),intent(in)::n
    character(:),allocatable::raw
    if(n<0.or.n>255)error stop "byte value out of range"
    raw=achar(int(n))
  end function

  integer(8) function fx_byte_at(s,n)result(v)
    character(*),intent(in)::s
    integer(8),intent(in)::n
    integer(8) i
    i=n
    if(i<0)i=i+len(s)
    if(i<0.or.i>=len(s))error stop "byte index out of bounds"
    v=iachar(s(i+1:i+1))
  end function

  function fx_subbytes(s,first,last)result(raw)
    character(*),intent(in)::s
    integer(8),intent(in)::first,last
    character(:),allocatable::raw
    integer(8) i,j,n
    i=first;j=last;n=len(s,kind=8)
    if(i<0)i=i+n
    if(j<0)j=j+n
    i=max(0_8,min(n,i));j=max(i,min(n,j))
    raw=s(i+1:j)
  end function

  function fx_base64(s)result(text)
    character(*),intent(in)::s
    character(:),allocatable::text
    character(64),parameter::digits='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
    integer i,j,k,x,p,n,tail
    n=len(s)
    if(n>50331648)error stop "text byte limit"
    allocate(character(4*((n+2)/3))::text)
    j=1
    do i=1,n,3
      tail=min(3,n-i+1)
      x=0
      do k=1,tail
        x=ior(x,shiftl(iachar(s(i+k-1:i+k-1)),24-8*k))
      end do
      do k=0,3
        p=ibits(x,18-6*k,6)+1
        text(j:j)=merge(digits(p:p),'=',k<=tail)
        j=j+1
      end do
    end do
  end function

  subroutine fx_write(path,text)
    character(*),intent(in)::path,text
    integer u
    call fx_path(path)
    open(newunit=u,file=path,status="new",action="write",access="stream",form="unformatted")
    write(u)text
    close(u)
  end subroutine

  function fx_integer(n)result(text)
    integer(8),intent(in)::n
    character(:),allocatable::text
    character(32) tmp
    write(tmp,'(i0)')n
    text=trim(tmp)
  end function

  integer function fx_boundary(s,k) result(pos)
    character(*),intent(in)::s
    integer(8),intent(in)::k
    integer j,cp
    pos=1
    do j=1,int(min(k,len(s,kind=8)))
      if(pos>len(s))exit
      if(iachar(s(pos:pos))<128)then
        pos=pos+1
      else
        cp=fx_next(s,pos,0)
      end if
    end do
  end function

  function fx_piece(s,first,last)result(text)
    character(*),intent(in)::s
    integer(8),intent(in)::first,last
    character(:),allocatable::text
    integer(8) n,x,y
    integer left,right
    x=first;y=last
    if(x<0.or.y<0)then
      n=fx_len(s)
      if(x<0)x=n+x
      if(y<0)y=n+y
    end if
    x=max(0_8,x);y=max(0_8,y)
    left=fx_boundary(s,x)
    right=fx_boundary(s,y)
    text=s(left:right-1)
  end function

  function fx_at(s,index)result(text)
    character(*),intent(in)::s
    integer(8),intent(in)::index
    character(:),allocatable::text
    integer(8) i
    integer first,last,cp
    i=index
    if(i<0)i=i+fx_len(s)
    if(i<0.or.i>=len(s,kind=8))error stop "string index"
    first=fx_boundary(s,i)
    if(first>len(s))error stop "string index"
    last=first
    cp=fx_next(s,last,0)
    text=s(first:last-1)
  end function

  logical function fx_equal(a,b)
    character(*),intent(in)::a,b
    fx_equal=len(a)==len(b).and.a==b
  end function
end module
