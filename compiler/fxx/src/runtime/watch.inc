integer function dbg_number(s)result(n)
  character(*),intent(in)::s
  integer rc
  n=-1
  if(len_trim(s)<1.or.verify(trim(s),"0123456789")/=0)return
  read(s,*,iostat=rc)n
  if(rc/=0)n=-1
end function

subroutine dbg_add(where,file,ok)
  use iso_fortran_env,only:error_unit
  character(*),intent(in)::where,file
  logical,intent(out)::ok
  integer pos,n,j
  character(1024) name
  ok=.false.
  pos=index(where,":",back=.true.)
  name=file
  if(pos>0)name=where(:pos-1)
  n=dbg_number(where(pos+1:))
  if(n<=0.or.len_trim(name)==0)then
    write(error_unit,'(a)')"expected break [file:]line"
    return
  end if
  ok=.true.
  do j=1,dbg_count
    if(name==dbg_file(j).and.n==dbg_line(j))return
  end do
  if(dbg_count==size(dbg_line))then
    write(error_unit,'(a)')"breakpoint table full"
    ok=.false.
    return
  end if
  dbg_count=dbg_count+1
  dbg_line(dbg_count)=n
  dbg_file(dbg_count)=name
  write(error_unit,'(a,i0)')"breakpoint "//trim(name)//":",n
end subroutine

logical function dbg_pause(file,row,depth)result(stopped)
  use iso_fortran_env,only:error_unit
  character(*),intent(in)::file
  integer,intent(in)::row,depth
  character(1200) initial
  logical ok
  integer j
  if(dbg_initial)then
    dbg_initial=.false.
    call get_environment_variable("FPP_FIRST_BREAK",initial)
    if(len_trim(initial)>0)then
      call dbg_add(trim(initial),file,ok)
      if(.not.ok)error stop 2
      dbg_step=.false.
    end if
  end if
  stopped=dbg_step.and.depth<=dbg_depth
  do j=1,dbg_count
    if(file==dbg_file(j).and.dbg_line(j)==row)stopped=.true.
  end do
  if(stopped)then
    write(error_unit,'(a,i0,a,i0)')"stopped "//file//":",row," depth ",depth
    dbg_leave=.false.
  end if
end function

subroutine dbg_input(file,row,depth)
  use iso_fortran_env,only:input_unit,error_unit,output_unit
  character(*),intent(in)::file
  integer,intent(in)::row,depth
  integer rc,sep,j
  logical ok
  character(1400) line,command,param
  dbg_all=.false.
  dbg_found=.false.
  dbg_requested=""
  flush(output_unit)
  do
    write(error_unit,'(a)',advance='no')"(fpp) "
    flush(error_unit)
    read(input_unit,'(a)',iostat=rc)line
    if(rc/=0)then
      ! A closed terminal cannot answer further breakpoint prompts.
      dbg_count=0
      line="continue"
    end if
    line=adjustl(line)
    sep=index(line," ")
    if(sep==0)cycle
    command=line(:sep-1)
    param=adjustl(line(sep+1:))
    select case(command)
    case("quit","q")
      stop 0,quiet=.true.
    case("step","s","next","n","finish","f","continue","c")
      dbg_leave=.true.
      dbg_step=command/="c".and.command/="continue"
      dbg_depth=huge(1)
      if(command=="next".or.command=="n")dbg_depth=depth
      if(command=="finish".or.command=="f")dbg_depth=depth-1
      return
    case("break","b")
      call dbg_add(trim(param),file,ok)
    case("clear")
      dbg_count=0
      write(error_unit,'(a)')"breakpoints cleared"
    case("breakpoints")
      do j=1,dbg_count
        write(error_unit,'(a,i0)')trim(dbg_file(j))//":",dbg_line(j)
      end do
    case("backtrace","bt","where")
      call fpp_traceback(row)
    case("locals","l")
      dbg_all=.true.
      return
    case("print","p")
      if(len_trim(param)>len(dbg_requested))then
        write(error_unit,'(a)')"name too long"
        cycle
      end if
      dbg_requested=trim(param)
      return
    case default
      write(error_unit,'(a)')"step, next, finish, continue, break [file:]line, breakpoints, clear, print NAME, locals, bt, quit"
    end select
  end do
end subroutine

subroutine dbg_text(name,text)
  use iso_fortran_env,only:error_unit
  character(*),intent(in)::name,text
  integer i,k,n
  character(:),allocatable::visible
  visible=""
  n=min(256,len(text))
  if(n<len(text))then
    do while(n>0)
      if(iand(iachar(text(n+1:n+1)),192)/=128)exit
      n=n-1
    end do
  end if
  do i=1,n
    k=iachar(text(i:i))
    if(k<32.or.k==127)then
      visible=visible//"?"
    else
      visible=visible//text(i:i)
    end if
  end do
  if(n<len(text))visible=visible//"..."
  write(error_unit,'(a)')name//" = "//visible
end subroutine
