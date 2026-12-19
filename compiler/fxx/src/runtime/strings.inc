! String values are valid UTF-8. Bytes have no decoding requirement.
integer function next_scalar(s,i,line) result(cp)
  character(*),intent(in)::s
  integer,intent(inout)::i
  integer,intent(in)::line
  integer first,k,extra,n,min_cp
  if(i<1.or.i>len(s))call fpp_error("text index out of bounds",line)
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
    call fpp_error("invalid UTF-8 leading byte",line)
  end select
  if(i+extra-1>len(s))call fpp_error("truncated UTF-8",line)
  do k=1,extra
    n=iachar(s(i:i));i=i+1
    if(n<128.or.n>191)call fpp_error("invalid UTF-8 continuation",line)
    cp=64*cp+n-128
  end do
  if(cp<min_cp.or.cp>1114111.or.(cp>=55296.and.cp<=57343))call fpp_error("invalid Unicode scalar",line)
end function
integer(8) function count_chars(s,line) result(n)
  character(*),intent(in)::s
  integer,intent(in)::line
  integer i,cp
  i=1;n=0
  do while(i<=len(s))
    cp=next_scalar(s,i,line);n=n+1
  end do
end function
subroutine validate_utf8(s,line)
  character(*),intent(in)::s
  integer,intent(in)::line
  integer(8)n
  n=count_chars(s,line)
end subroutine
subroutine encode_cp(value,line,out)
  integer(8),intent(in)::value
  integer,intent(in)::line
  character(:),allocatable,intent(out)::out
  integer n
  if(value<0.or.value>1114111.or.(value>=55296.and.value<=57343))call fpp_error("invalid Unicode scalar",line)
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
integer(8) function single_cp(text,line)result(n)
  character(*),intent(in)::text
  integer,intent(in)::line
  integer i
  i=1;n=next_scalar(text,i,line)
  if(i/=len(text)+1)call fpp_error("ord requires one Unicode scalar",line)
end function
integer function string_order(a,b)result(c)
  character(*),intent(in)::a,b
  integer i,k
  ! Bytewise lexicographic order preserves Unicode scalar order. Include
  ! trailing blanks, unlike Fortran's ordinary padded comparison.
  do i=1,min(len(a),len(b))
    k=iachar(a(i:i))-iachar(b(i:i))
    if(k/=0)then
      c=k;return
    end if
  end do
  c=len(a)-len(b)
end function
subroutine join_text(a,b,line,t)
  character(*),intent(in)::a,b
  integer,intent(in)::line
  character(:),allocatable,intent(out)::t
  if(len(a)>fpp_text_max-len(b))call fpp_error("text byte limit",line)
  t=a//b
end subroutine
subroutine times_text(a,n,line,t)
  character(*),intent(in)::a
  integer(8),intent(in)::n
  integer,intent(in)::line
  character(:),allocatable,intent(out)::t
  if(n<=0.or.len(a)==0)then
    t='';return
  end if
  if(n>fpp_text_max/len(a))call fpp_error("text byte limit",line)
  t=repeat(a,int(n))
end subroutine
integer(8) function text_find(a,b,bytes,line)result(n)
  character(*),intent(in)::a,b
  logical,intent(in)::bytes
  integer,intent(in)::line
  integer k
  k=index(a,b)
  n=k-1
  if(.not.bytes.and.k>1)n=count_chars(a(:k-1),line)
end function
integer function checked_byte(x,n,line)result(i)
  integer(8),intent(in)::x
  integer,intent(in)::n,line
  integer(8)offset
  offset=x
  if(offset<0)offset=offset+n
  if(offset<0.or.offset>=n)call fpp_error("byte index out of bounds",line)
  i=int(offset)+1
end function
subroutine char_at(text,index0,line,t)
  character(*),intent(in)::text
  integer(8),intent(in)::index0
  integer,intent(in)::line
  character(:),allocatable,intent(out)::t
  integer start,i,cp
  integer(8)k
  k=index0
  if(k<0)k=count_chars(text,line)+k
  if(k<0.or.k>=len(text))call fpp_error("text index out of bounds",line)
  i=1
  do
    if(i>len(text))call fpp_error("text index out of bounds",line)
    start=i;cp=next_scalar(text,i,line)
    if(k==0)exit
    k=k-1
  end do
  t=text(start:i-1)
end subroutine
subroutine text_section(text,bytes,flags,lo,hi,step,line,t)
  character(*),intent(in)::text
  logical,intent(in)::bytes
  integer,intent(in)::flags,line
  integer(8),intent(in)::lo,hi,step
  character(:),allocatable,intent(out)::t
  integer,allocatable::offsets(:)
  integer n,i,k,skip,lenout,cp,start,finish,m,stat
  integer(8)first,last
  if(step==0)call fpp_error("zero step in slice",line)
  n=len(text)
  if(.not.bytes)n=int(count_chars(text,line))
  first=merge(0,n-1,step>0);last=merge(n,-1,step>0)
  if(btest(flags,0))then
    first=lo
    if(first<0)first=first+n
  end if
  if(btest(flags,1))then
    last=hi
    if(last<0)last=last+n
  end if
  if(step>0)then
    start=int(max(0_8,min(int(n,8),first)));finish=int(max(0_8,min(int(n,8),last)))
  else
    start=int(max(-1_8,min(int(n-1,8),first)));finish=int(max(-1_8,min(int(n-1,8),last)))
  end if
  skip=int(max(-int(n+1,8),min(int(n+1,8),step)))
  if((skip>0.and.start>=finish).or.(skip<0.and.start<=finish))then
    t='';return
  end if
  if(skip==1.and.(bytes.or.n==len(text)))then
    t=text(start+1:finish);return
  end if
  allocate(offsets(0:n),stat=stat)
  if(stat/=0)call fpp_error("cannot allocate slice offsets",line)
  i=1
  do k=0,n-1
    offsets(k)=i
    if(bytes)then
      i=i+1
    else
      cp=next_scalar(text,i,line)
    end if
  end do
  offsets(n)=i
  lenout=0
  do k=start,finish-sign(1,skip),skip
    lenout=lenout+offsets(k+1)-offsets(k)
  end do
  allocate(character(lenout)::t,stat=stat)
  if(stat/=0)call fpp_error("cannot allocate text slice",line)
  i=1
  do k=start,finish-sign(1,skip),skip
    m=offsets(k+1)-offsets(k)
    t(i:i+m-1)=text(offsets(k):offsets(k+1)-1);i=i+m
  end do
end subroutine
subroutine as_hex(raw,line,out)
  character(*),intent(in)::raw
  integer,intent(in)::line
  character(:),allocatable,intent(out)::out
  character(*),parameter::digits='0123456789abcdef'
  integer i,k,n
  if(len(raw)>fpp_text_max/2)call fpp_error("text byte limit",line)
  allocate(character(2*len(raw))::out)
  do i=1,len(raw)
    k=iachar(raw(i:i));n=mod(k,16)+1
    out(2*i-1:2*i)=digits(k/16+1:k/16+1)//digits(n:n)
  end do
end subroutine
subroutine number_string(i,out)
  integer(8),intent(in)::i
  character(:),allocatable,intent(out)::out
  ! Work in the nonpositive range. The magnitude of INT64_MIN cannot
  ! be represented as a nonnegative signed 64-bit integer.
  character(20)raw
  integer(8)v
  integer j
  v=i
  if(v>0)v=-v
  j=len(raw)
  do
    raw(j:j)=achar(48-int(mod(v,10_8)))
    v=v/10_8
    if(v==0)exit
    j=j-1
  end do
  if(i<0)then
    j=j-1
    raw(j:j)='-'
  end if
  out=raw(j:)
end subroutine
subroutine float_string(x,out)
  real(8),intent(in)::x
  character(:),allocatable,intent(out)::out
  character(48)raw
  write(raw,'(es26.16e3)')x
  out=trim(adjustl(raw))
end subroutine
subroutine text_argument(pos,line,out)
  integer,intent(in)::pos,line
  character(:),allocatable,intent(out)::out
  integer n,ios
  if(pos<1.or.pos>command_argument_count())call fpp_error("missing or too long text argument",line)
  ! Flang reports a nonzero status for a present, zero-length argument.
  ! The argument count distinguishes this from an absent position.
  n=-1
  call get_command_argument(pos,length=n,status=ios)
  if((ios/=0.and.n/=0).or.n<0.or.n>fpp_text_max)call fpp_error("missing or too long text argument",line)
  allocate(character(n)::out)
  if(n==0)return
  call get_command_argument(pos,out,status=ios)
  if(ios/=0)call fpp_error("cannot read text argument",line)
  call validate_utf8(out,line)
end subroutine
subroutine check_path(path,line)
  character(*),intent(in)::path
  integer,intent(in)::line
  if(len(path)==0.or.index(path,achar(0))/=0.or.len_trim(path)/=len(path))call fpp_error("invalid file path",line)
end subroutine
subroutine load_string(path,bytes,line,out)
  character(*),intent(in)::path
  logical,intent(in)::bytes
  integer,intent(in)::line
  character(:),allocatable,intent(out)::out
  integer fd,ios,cl
  integer(8)n
  call check_path(path,line)
  open(newunit=fd,file=path,status="old",action="read",access="stream",form="unformatted",iostat=ios)
  if(ios/=0)call fpp_error("cannot open input file",line)
  n=-1
  inquire(unit=fd,size=n,iostat=ios)
  if(ios/=0.or.n<0.or.n>fpp_text_max)then
    close(fd,iostat=cl)
    call fpp_error("invalid file size or text byte limit",line)
  end if
  allocate(character(int(n))::out,stat=ios)
  if(ios==0.and.n>0)read(fd,iostat=ios)out
  close(fd,iostat=cl)
  if(ios/=0.or.cl/=0)call fpp_error("cannot read input file",line)
  if(.not.bytes)call validate_utf8(out,line)
end subroutine
subroutine store_string(path,text,line)
  character(*),intent(in)::path,text
  integer,intent(in)::line
  integer fd,ios
  call check_path(path,line)
  open(newunit=fd,file=path,status="new",action="write",access="stream",form="unformatted",iostat=ios)
  if(ios/=0)call fpp_error("cannot create output file, choose a new filename",line)
  if(len(text)>0)write(fd,iostat=ios)text
  if(ios/=0)then
    close(fd,status='delete',iostat=ios)
    call fpp_error("cannot write output file",line)
  end if
  close(fd,iostat=ios)
  if(ios/=0)call fpp_error("cannot close output file",line)
end subroutine

logical function fpp_space(cp)
  integer,intent(in)::cp
  select case(cp)
  case(9:13,28:32,133,160,5760,8192:8202,8232,8233,8239,8287,12288)
    fpp_space=.true.
  case default
    fpp_space=.false.
  end select
end function

subroutine fpp_strip(s,line,t)
  character(*),intent(in)::s
  integer,intent(in)::line
  character(:),allocatable,intent(out)::t
  integer first,last,pos,start,cp
  pos=1;first=0;last=0
  do while(pos<=len(s))
    start=pos
    cp=next_scalar(s,pos,line)
    if(fpp_space(cp))cycle
    if(first==0)first=start
    last=pos-1
  end do
  t=s(max(1,first):last)
end subroutine

logical function fpp_edge(text,part,suffix)result(matches)
  character(*),intent(in)::text,part
  logical,intent(in)::suffix
  integer start
  matches=.false.
  if(len(part)>len(text))return
  start=1
  if(suffix)start=len(text)-len(part)+1
  matches=text(start:start+len(part)-1)==part
end function
