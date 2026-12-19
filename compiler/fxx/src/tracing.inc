  ! Thread-capable programs get a pointer to the current OS thread's record.
  ! Keep the ordinary standalone build free of system-library dependencies.
  subroutine trace_declarations()
    if(nproc==0)return
    if(.not.system_mode)then
      call put('integer :: fpp_depth=0')
      call put('integer :: fpp_frame('//str(max_recursion+1)//'), fpp_line('//str(max_recursion+1)//')')
      return
    end if
    call put('type,bind(c) :: fpp_stack')
    call put('integer(c_int32_t) :: depth,frame(2049),line(2049)')
    call put('end type')
    call put('interface')
    call put('function fpp_trace_address()bind(c)result(ptr)')
    call put('import c_ptr')
    call put('type(c_ptr) :: ptr')
    call put('end function')
    call put('end interface')
  end subroutine
  subroutine trace_local()
    if(system_mode.and.nproc>0)call put('type(fpp_stack),pointer :: trace_state')
  end subroutine
  subroutine trace_connect()
    if(system_mode.and.nproc>0)call put('call c_f_pointer(fpp_trace_address(),trace_state)')
  end subroutine
  subroutine trace_stmt(source)
    character(*),intent(in)::source
    character(:),allocatable::s
    integer k
    s=source
    if(system_mode)then
      do
        k=index(s,'fpp_')
        if(k==0)exit
        s=s(:k-1)//'trace_state%'//s(k+4:)
      end do
    end if
    call put(s)
  end subroutine
