  function diagnostic_string(text)result(result)
    character(*),intent(in)::text
    character(:),allocatable::result
    character(*),parameter::hex='0123456789abcdef'
    integer i,c,h,l
    result='"'
    do i=1,len(text)
      c=iachar(text(i:i))
      select case(c)
      case(34,92)
        result=result//achar(92)//text(i:i)
      case(:31)
        h=c/16+1;l=mod(c,16)+1
        result=result//achar(92)//'u00'//hex(h:h)//hex(l:l)
      case default
        result=result//text(i:i)
      end select
    end do
    result=result//'"'
  end function

  ! JSON locations remain one-based byte offsets. For the terminal, adjust
  ! the caret for UTF-8, common combining marks and wide CJK/emoji glyphs.
  integer function caret_width(raw,offset)result(columns)
    character(*),intent(in) :: raw
    integer,intent(in) :: offset
    integer at,last,cp,extra,j,c
    last=min(len(raw),max(0,offset-1));at=1;columns=0
    do while(at<=last)
      cp=iachar(raw(at:at));at=at+1;extra=0
      select case(cp)
      case(194:223);extra=1;cp=iand(cp,31)
      case(224:239);extra=2;cp=iand(cp,15)
      case(240:244);extra=3;cp=iand(cp,7)
      end select
      do j=1,extra
        if(at>last)exit
        c=iachar(raw(at:at))
        if(c<128.or.c>191)exit
        cp=64*cp+c-128;at=at+1
      end do
      select case(cp)
      case(768:879,8205,65024:65039)
        cycle
      case(4352:4447,9001:9002,11904:42191,44032:55203,63744:64255,65040:65049,65072:65135, &
           65281:65376,65504:65510,127744:129791,131072:262141)
        columns=columns+2
      case default
        columns=columns+1
      end select
    end do
  end function

  subroutine fail(msg,code)
    character(*),intent(in)::msg
    integer,intent(in),optional::code
    character(:),allocatable::path,id
    character(8)format
    integer row,rc
    path=trim(filename);row=ln
    if(ln>0.and.ln<=ns)then
      path=trim(files(owner(ln)));row=source_line(ln)
    end if
    id='FPP1000'
    if(present(code))id='FPP'//str(code)
    call get_environment_variable('FPLUS_DIAGNOSTICS',format,status=rc)
    if(rc==0.and.format=='json')then
      write(error_unit,'(a)')'[{"severity":"error","code":"'//id//'","file":'//diagnostic_string(path)// &
        ',"line":'//str(max(1,row))//',"byte_column":'//str(max(1,idx))//',"message":'//diagnostic_string(msg)//'}]'
      stop 1,quiet=.true.
    end if
    write(error_unit,'(a)')path//':'//str(row)//':'//str(idx)//': '//msg//' ['//id//']'
    if(ln>0.and.ln<=ns)then
      write(error_unit,'(a)')trim(line(ln)%text)
      write(error_unit,'(a)')repeat(' ',caret_width(line(ln)%text,idx))//'^'
    end if
    stop 1,quiet=.true.
  end subroutine
