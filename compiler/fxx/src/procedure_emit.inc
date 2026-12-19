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
  subroutine plan_bodies()
    ! All declarations and bodies have already been checked. Keep the full
    ! set whenever a procedure can be reached through another entry point,
    ! an indirect call, a different compilation unit or a source observer.
    integer,allocatable :: queue(:)
    integer first,last,head,tail,i,h
    if(allocated(emit_body))deallocate(emit_body)
    allocate(emit_body(nproc));emit_body=.true.
    if(nproc==0.or.library.or.checking.or.separate.or.session.or.export_module)return
    if(profiling.or.watchpoints.or.uses_ffi.or.any(procs(:nproc)%foreign))return
    if(any(v(:nn)%op=='invoke_fn'.or.v(:nn)%op=='fnvalue'))return
    allocate(queue(nproc));emit_body=.false.
    first=1;last=main_end;head=1;tail=0
    do
      do i=first,last
        if(v(i)%op/='call'.and.v(i)%op/='deferred')cycle
        h=aux(i)
        if(h<1.or.h>nproc)then
          emit_body=.true.
          return
        end if
        if(emit_body(h))cycle
        tail=tail+1;queue(tail)=h;emit_body(h)=.true.
      end do
      if(head>tail)exit
      h=queue(head);head=head+1
      first=procs(h)%first;last=procs(h)%last
    end do
  end subroutine

  subroutine procedure_bodies(file_id)
    integer,intent(in),optional::file_id
    integer h,i
    character(:),allocatable::args,head
    do h=1,nproc
      if(.not.emit_body(h))cycle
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
        cleanup_slot=0
        if(m1_profile)then
          do i=spec%first,spec%last
            if(v(i)%op=='deferred'.and.is_result_node(i))cleanup_slot=spec%retval
          end do
        end if
        if(cleanup_slot>0)then
          call put('integer :: fpp_cleanup_line')
          call put('character(:),allocatable :: fpp_cleanup_error')
        end if
        call trace_local()
        call trace_connect()
        if(cleanup_slot>0)call put('fpp_cleanup_line=0')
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
