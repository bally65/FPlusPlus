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
      write(error_unit,'(a)')repeat(' ',min(linecap,max(0,idx-1)))//'^'
    end if
    stop 1,quiet=.true.
  end subroutine
