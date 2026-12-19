! Parse an already validated UTF-8 string once. Substrings always begin and
! end on scalar boundaries. Preserve final empty fields for explicit separators.
subroutine append_field(items,s,line)
  type(fpp_store),intent(inout)::items
  character(*),intent(in)::s
  integer,intent(in)::line
  integer k,rc
  k=items%n+1
  call store_reserve(items,k,line)
  allocate(character(len(s))::items%sv(k)%text,stat=rc)
  if(rc/=0)call fpp_error("field allocation failed",line)
  items%sv(k)%text(:)=s
  items%n=k
end subroutine

subroutine fpp_split(s,separator,mode,line,items)
  character(*),intent(in)::s,separator
  integer,intent(in)::mode,line
  type(fpp_store),intent(out)::items
  integer first,pos,n,cp,before
  logical delim
  call store_init(items,17)
  first=1
  n=len(s)
  if(mode==0)then
    if(len(separator)==0)call fpp_error("split requires a nonempty separator",line)
    do
      pos=index(s(first:),separator)
      if(pos==0)exit
      pos=first+pos-1
      call append_field(items,s(first:pos-1),line)
      first=pos+len(separator)
    end do
    call append_field(items,s(first:),line)
    return
  end if
  pos=1
  do while(pos<=n)
    before=pos
    cp=next_scalar(s,pos,line)
    if(mode==1)then
      delim=fpp_space(cp)
    else
      select case(cp)
      case(10:13,28:30,133,8232,8233)
        delim=.true.
      case default
        delim=.false.
      end select
      if(cp==13.and.pos<=n)then
        if(iachar(s(pos:pos))==10)pos=pos+1
      end if
    end if
    if(delim)then
      if(mode/=1.or.before>first)call append_field(items,s(first:before-1),line)
      first=pos
    end if
  end do
  if(first<=n)call append_field(items,s(first:),line)
end subroutine

subroutine fpp_join(items,sep,line,text)
  type(fpp_store),intent(in)::items
  character(*),intent(in)::sep
  integer,intent(in)::line
  character(:),allocatable,intent(out)::text
  integer(8) total
  integer i,n,k,rc
  total=max(0,items%n-1)*len(sep,kind=8)
  do i=1,items%n
    total=total+len(items%sv(i)%text)
  end do
  if(total>fpp_text_max)call fpp_error("joined text exceeds text limit",line)
  allocate(character(total)::text,stat=rc)
  if(rc/=0)call fpp_error("join allocation failed",line)
  k=1
  do i=1,items%n
    if(i>1)then
      n=len(sep)
      text(k:k+n-1)=sep
      k=k+n
    end if
    n=len(items%sv(i)%text)
    text(k:k+n-1)=items%sv(i)%text
    k=k+n
  end do
end subroutine

subroutine fpp_counts(items,line,counts)
  type(fpp_store),intent(in)::items
  integer,intent(in)::line
  type(fpp_store),intent(out)::counts
  integer i,k,old
  call store_init(counts,24)
  do i=1,items%n
    old=counts%n
    call store_insert(counts,items%sv(i)%text,k,line)
    if(k>old)counts%iv(k)=0
    counts%iv(k)=counts%iv(k)+1
  end do
end subroutine
