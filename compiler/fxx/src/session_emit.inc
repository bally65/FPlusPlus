  recursive function session_type(ty,prec)result(s)
    integer,intent(in)::ty,prec
    integer j,h
    character(:),allocatable::s
    s=str(ty)//'/'//str(prec)
    if(ty>=record_key.or.ty<=tensor_key)return
    h=record_key-ty
    s=s//'/'//trim(records(h)%name)//'('
    do j=1,records(h)%n
      s=s//trim(records(h)%fields(j))//'='//session_type(records(h)%ty(j),records(h)%prec(j))//','
    end do
    s=s//')'
  end function
  recursive subroutine state_value(ty,expr,writing)
    integer,intent(in)::ty
    character(*),intent(in)::expr
    logical,intent(in)::writing
    integer id,j
    if(ty<=tensor_key)then
      id=(tensor_key-ty)/2;j=merge(4,8,mod(tensor_key-ty,2)==0)
      if(writing)then
        call put('write(state_fd)'//expr//'%dims,'//expr//'%x'//str(j))
      else
        call put('block')
        call put('integer :: dims('//str(id)//')')
        call put('read(state_fd)dims')
        call put('call tensor_allocate('//expr//',int(dims,8),'//str(j)//',0)')
        call put('read(state_fd)'//expr//'%x'//str(j))
        call put('end block')
      end if
      return
    end if
    if(ty<record_key)then
      id=record_key-ty
      if(.not.records(id)%enumeration)then
        do j=1,records(id)%n
          if(records(id)%is_result.and.j==3)call put('if('//expr//'%field1/=0)then')
          call state_value(records(id)%ty(j),expr//'%field'//str(j),writing)
          if(records(id)%is_result.and.j==3)call put('end if')
        end do
        return
      end if
    end if
    if(ty==text_kind.or.ty==bytes_kind)then
      if(writing)then
        call put('call checkpoint_string(state_fd,'//expr//')')
      else
        call put('call restore_string(state_fd,'//expr//')')
      end if
    else if(ty<=-11.and.ty>=-38)then
      if(writing)then
        call put('call checkpoint_store(state_fd,'//expr//')')
      else
        call put('call restore_store(state_fd,'//expr//','//str(-ty)//')')
      end if
    else
      if(writing)then
        call put('write(state_fd)'//expr)
      else
        call put('read(state_fd)'//expr)
      end if
    end if
  end subroutine
  subroutine checkpoint(frame,id,writing)
    type(frame_info),intent(in)::frame
    integer,intent(in)::id
    logical,intent(in)::writing
    character(:),allocatable::schema,flag,stem,x
    integer j,k,h
    flag='.false.';if(writing)flag='.true.'
    call put('block')
    call put('integer state_fd,rc')
    if(writing)call put('integer(8) :: positions('//str(size(frame%ids))//')')
    call put('character(4096) base')
    call put('call get_environment_variable("FPLUS_CELL",base,status=rc)')
    call put('if(rc/=0.or.len_trim(base)==0)error stop "missing REPL path"')
    stem='open(newunit=state_fd,file=trim(base)//".state'//str(id)//'",access="stream",form="unformatted",'
    if(writing)then
      call put(stem//'action="write",status="replace",iostat=rc)')
    else
      call put(stem//'action="read",status="old",iostat=rc)')
    end if
    call put('if(rc/=0)error stop "cannot open session state"')
    call put("call state_schema(state_fd,'FPP2:"//str(size(frame%ids))//"',"//flag//")")
    do j=1,size(frame%ids)
      if(writing)call put('inquire(unit=state_fd,pos=positions('//str(j)//'))')
      k=frame%ids(j)
      schema=trim(frame%names(j))//'='//session_type(v(k)%ty,v(k)%prec)
      do h=1,count(v(k)%d>0)
        schema=schema//'/'//str(v(k)%d(h))
      end do
      if(v(k)%op=='const')schema=schema//'/literal='//val(k)
      call put('call state_schema(state_fd,'//fstring(schema)//','//flag//')')
      if(v(k)%op=='const')cycle
      x=name(k)
      if(.not.writing.and.v(k)%d(1)>0)then
        call put('if(allocated('//x//'))deallocate('//x//')')
        call put('allocate('//x//'(0:'//str(v(k)%n-1)//'))')
      end if
      call state_value(v(k)%ty,x,writing)
    end do
    if(writing)call put('write(state_fd)positions')
    call put('close(state_fd,iostat=rc)')
    call put('if(rc/=0)error stop "cannot close REPL state"')
    call put('end block')
  end subroutine
