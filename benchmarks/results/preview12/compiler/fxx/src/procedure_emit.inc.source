  subroutine call_native(i)
    integer,intent(in)::i
    integer j,k
    character(:),allocatable::args,depth
    args='';k=v(i)%a
    do j=1,procs(aux(i))%argc
      args=','//ref(v(k)%b)//args
      k=v(k)%a
    end do
    depth='1'
    if(i>main_end)depth='fdep+1'
    call trace_stmt('fpp_line('//depth//')='//location(i))
    if(caller_result(i))then
      call put('call func'//str(aux(i))//'('//depth//args//','//name(i)//')')
    else
      call put(name(i)//'=func'//str(aux(i))//'('//depth//args//')')
    end if
  end subroutine
  subroutine procedure_bodies(file_id)
    integer,intent(in),optional::file_id
    integer h,i
    character(:),allocatable::args,head
    do h=1,nproc
      associate(spec=>procs(h))
        if(present(file_id))then
          if(owner(spec%header)/=file_id)cycle
          unit_offset=spec%first-1
        end if
        args='fdep'
        do i=1,spec%argc
          args=args//','//name(spec%params(i))
        end do
        if(caller_result(spec%retval))then
          head='recursive subroutine func'//str(h)//'('//args//','//name(spec%retval)//')'
        else
          head='recursive function func'//str(h)//'('//args//') result('//name(spec%retval)//')'
        end if
        if(present(file_id))then
          call put('module procedure func'//str(h))
        else
          call put(head)
          call put('implicit none')
          call put('integer,intent(in) :: fdep')
        end if
        call put('integer :: i,j,l,r')
        do i=spec%first,spec%last
          if(present(file_id).and.(v(i)%op=='formal'.or.v(i)%op=='nresult'))cycle
          if(v(i)%material)call declare(i)
        end do
        if(profiling.and..not.spec%foreign)call put('integer :: fp_caller')
        call trace_local()
        call trace_connect()
        if(profiling.and..not.spec%foreign)call put('fp_caller=fp_last')
        current_first=spec%first
        call trace_stmt('fpp_depth=fdep;fpp_frame(fdep)='//str(h))
        call put('if(fdep>'//str(max_recursion)//')call fpp_error("recursion limit in '// &
          trim(spec%name)//'",'//str(source_line(spec%header))//')')
        if(spec%foreign)then
          call ffi_wrapper(h)
        else
          do i=spec%first,spec%last
            if(v(i)%material)call generate(i)
          end do
        end if
        if(present(file_id))then
          call put('end procedure func'//str(h))
        else if(caller_result(spec%retval))then
          call put('end subroutine')
        else
          call put('end function')
        end if
      end associate
    end do
  end subroutine
