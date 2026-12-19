  subroutine emit_function_value(i)
    integer,intent(in)::i
    integer a
    character(:),allocatable::z
    z=name(i);a=v(i)%a
    call put(z//'%field1='//str(aux(i)))
    if(a==0)return
    if(is_store(a))then
      call put('call store_copy('//ref(a)//','//z//'%field2,'//location(i)//')')
    else if(is_dynamic(a))then
      call put('call tensor_copy('//ref(a)//','//z//'%field2,'//location(i)//')')
    else
      call put(z//'%field2='//ref(a))
    end if
  end subroutine

  subroutine emit_indirect(i)
    integer,intent(in)::i
    integer j,h,k,a,n,r
    character(:),allocatable::list,x,depth
    a=v(i)%a;x=name(a);k=v(i)%b
    r=record_key-v(a)%ty
    list='';depth='1'
    if(i>main_end)depth='fdep+1'
    do while(k>0)
      list=','//ref(v(k)%b)//list;k=v(k)%a
    end do
    associate(spec=>records(r))
      n=ubound(spec%arg_ty,1)
      if(spec%bound)list=','//x//'%field2'//list
      call trace_stmt('fpp_line('//depth//')='//location(i))
      call put('select case('//x//'%field1)')
      do h=1,nproc
        j=procs(h)%fn_id
        if(procs(h)%argc/=n)cycle
        if(any(procs(h)%ty(:n)/=spec%arg_ty))cycle
        if(any(procs(h)%prec(:n)/=spec%arg_prec))cycle
        call put('case('//str(h)//')')
        if(caller_result(i))then
          call put('call func'//str(h)//'('//depth//list//','//name(i)//')')
        else
          call put(name(i)//'=func'//str(h)//'('//depth//list//')')
        end if
      end do
      call put('case default')
      call put('call fpp_error("invalid function value",'//location(i)//')')
      call put('end select')
    end associate
  end subroutine
