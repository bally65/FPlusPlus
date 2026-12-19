  logical function caller_result(i)result(ok)
    integer,intent(in)::i
    ok=is_text(i).or.is_record(i).or.is_dynamic(i)
  end function

  subroutine plan_destinations()
    ! Only fuse adjacent, single-use producer/return pairs. A procedure with
    ! mutable loop state must never reuse a live input as its output argument.
    integer i,a,b,uses
    if(allocated(destination))deallocate(destination)
    allocate(destination(0:nn));destination=0
    if(library.or.session)return
    do i=nn,main_end+1,-1
      if(.not.v(i)%material)cycle
      a=v(i)%a;b=v(i)%b
      if(a/=i-1.or.a==0)cycle
      if(.not.caller_result(a))cycle
      uses=v(a)%refs
      ! These operations are also marked as observable roots by plan().
      ! The root is not a second consumer of their output buffer.
      select case(v(a)%op)
      case('call','invoke_fn','tensor_band','tensor_fft','tensor_csr')
        uses=uses-1
      end select
      if(uses/=1)cycle
      if(v(i)%op=='setret'.and.v(b)%op=='nresult')then
        select case(v(a)%op)
        case('construct','result_ok','result_err','call','invoke_fn','tensor_band','tensor_fft','tensor_csr')
          destination(a)=b
        end select
      else if(v(i)%op=='result_ok'.and.v(a)%op=='construct')then
        destination(a)=-i
      end if
    end do
  end subroutine

  subroutine run_cleanup(id)
    integer,intent(in)::id
    character(:),allocatable :: value
    call call_native(id)
    if(cleanup_slot==0.or..not.is_result_node(id))return
    value=name(id)
    call put('if('//value//'%field1==0.and.fpp_cleanup_line==0)then')
    call put('fpp_cleanup_line='//location(id))
    call put("fpp_cleanup_error='deferred call failed at line "//location(id)//" ' // "//value//"%field2")
    call put('end if')
  end subroutine

  subroutine unwind_until(i,first)
    integer,intent(in)::i,first
    integer j
    do j=i-1,first,-1
      if(v(j)%op/='deferred')cycle
      if(v(j)%cleanup_end/=0.and.v(j)%cleanup_end<i)cycle
      call run_cleanup(j)
    end do
  end subroutine

  subroutine finish_native(i)
    integer,intent(in)::i
    character(:),allocatable :: slot
    call unwind_until(i,current_first)
    if(cleanup_slot>0)then
      call put('if(fpp_cleanup_line/=0)then')
      if(is_result_node(cleanup_slot))then
        slot=name(cleanup_slot)
        call put("if("//slot//"%field1==0)fpp_cleanup_error="//slot//"%field2//' | '//fpp_cleanup_error")
        call put(slot//'%field1=0')
        call put(slot//'%field2=fpp_cleanup_error')
      else
        call put('call fpp_error(fpp_cleanup_error,fpp_cleanup_line)')
      end if
      call put('end if')
    end if
    if(profiling)call put('call fpp_profile_resume(fp_caller)')
    call trace_stmt('fpp_depth=fdep-1')
    call put('return')
  end subroutine

  subroutine build_result(i)
    integer,intent(in)::i
    integer a
    character(:),allocatable::out
    a=v(i)%a;out=name(i)
    if(v(i)%op=='result_err')then
      call put(out//'%field1=0')
      call put(out//'%field2='//ref(a))
      return
    end if
    call put(out//'%field1=1')
    call put(out//"%field2=''")
    if(destination(a)==-i)return
    if(is_store(a))then
      call put('call store_copy('//ref(a)//','//out//'%field3,'//location(i)//')')
    else if(is_dynamic(a))then
      call put('call tensor_copy('//ref(a)//','//out//'%field3,'//location(i)//')')
    else
      call put(out//'%field3='//ref(a))
    end if
  end subroutine

  subroutine try_value(i)
    integer,intent(in)::i
    character(:),allocatable::input,output,x
    input=name(v(i)%a);output=name(v(i)%b)
    call put('if('//input//'%field1==0)then')
    call put(output//'%field1=0')
    call put(output//'%field2='//input//'%field2')
    call finish_native(i)
    call put('end if')
    x=input//'%field3'
    if(is_store(i))then
      call put('call store_copy('//x//','//name(i)//','//location(i)//')')
    else if(is_dynamic(i))then
      call put('call tensor_copy('//x//','//name(i)//','//location(i)//')')
    else
      call put(name(i)//'='//x)
    end if
  end subroutine

  function basename_of(j)result(s)
    integer,intent(in)::j
    character(:),allocatable::s
    s=trim(files(j))
    s=s(index(s,'/',back=.true.)+1:)
  end function

  subroutine traceback_body()
    integer i
    character(:),allocatable::label
    call put('subroutine fpp_traceback(row)')
    call put('use iso_fortran_env, only:error_unit')
    call put('integer,intent(in)::row')
    call put('integer :: frame,at')
    call trace_local()
    call trace_connect()
    call put('at=row')
    if(nproc>0)then
      call trace_stmt('do frame=fpp_depth,max(1,fpp_depth-63),-1')
      call trace_stmt('select case(fpp_frame(frame))')
      do i=1,nproc
        label='  in '//trim(procs(i)%name)//' at '//basename_of(owner(procs(i)%header))//':'
        call put('case('//str(i)//')')
        call put("write(error_unit,'(a,i0)')"//fstring(label)//',at')
      end do
      call put('end select')
      call trace_stmt('at=fpp_line(frame)')
      call put('end do')
      call trace_stmt('if(fpp_depth>64)then')
      call put("write(error_unit,'(a)') '  ... outer frames omitted'")
      call trace_stmt('at=fpp_line(1)')
      call put('end if')
    end if
    call put("write(error_unit,'(a,i0)')"//fstring('  in main at '//basename_of(1)//':')//',at')
    call put('end subroutine')
  end subroutine
