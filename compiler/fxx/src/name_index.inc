  ! Hashes choose a collision chain, never a unique identifier. After a
  ! branch, loop or inline scope only the surviving name prefix is valid.
  ! Keep the storage flat and grow geometrically with the symbol table.
  integer function key_code(word,unit_number)result(code)
    character(*),intent(in)::word
    integer,intent(in)::unit_number
    integer(int64) h
    integer j
    h=unit_number
    do j=1,len_trim(word)
      h=iand(h*131_int64+iachar(word(j:j)),2147483647_int64)
    end do
    code=int(ieor(h,shiftr(h,15)))
  end function

  subroutine expand_index(table)
    type(symbol_index),intent(inout)::table
    integer n,j,k,rc
    integer,allocatable::newcodes(:)
    n=max(128,table%used*2)
    allocate(newcodes(n),stat=rc)
    if(rc/=0)call fail('unable to allocate symbol index')
    if(table%used>0)newcodes(:table%used)=table%codes(:table%used)
    call move_alloc(newcodes,table%codes)
    if(allocated(table%heads))deallocate(table%heads,table%previous)
    allocate(table%heads(0:n-1),table%previous(n),stat=rc)
    if(rc/=0)call fail('unable to allocate symbol chains')
    table%heads=0
    do j=1,table%used
      k=iand(n-1,table%codes(j))
      table%previous(j)=table%heads(k)
      table%heads(k)=j
    end do
  end subroutine

  subroutine push_name(table,word,unit_number)
    type(symbol_index),intent(inout)::table
    character(*),intent(in)::word
    integer,intent(in)::unit_number
    integer j,code,k
    if(table%used==size(table%codes))call expand_index(table)
    code=key_code(word,unit_number)
    k=iand(code,ubound(table%heads,1))
    j=table%used+1
    table%codes(j)=code
    table%previous(j)=table%heads(k)
    table%heads(k)=j
    table%used=j
  end subroutine

  subroutine rewind_locals(kept)
    integer,intent(in)::kept
    integer j,k
    do j=local_names%used,kept+1,-1
      k=iand(local_names%codes(j),ubound(local_names%heads,1))
      local_names%heads(k)=local_names%previous(j)
    end do
    local_names%used=min(local_names%used,kept)
  end subroutine

  integer function bound_slot(id,local_only)result(j)
    character(*),intent(in)::id
    logical,intent(in)::local_only
    integer code,base
    ! The slow path also covers restored bindings from control-flow joins.
    do while(local_names%used<nb)
      call push_name(local_names,names(local_names%used+1),0)
    end do
    code=key_code(id,0)
    base=0
    if(local_only.or.owner(ln)>1)base=scope
    j=local_names%heads(iand(code,ubound(local_names%heads,1)))
    do while(j>base)
      if(level==0.or.j>scope.or.j<=globals)then
        if(local_names%codes(j)==code)then
          if(names(j)==id)return
        end if
      end if
      j=local_names%previous(j)
    end do
    j=0
  end function

  integer function declared_function(id,file)result(j)
    character(*),intent(in)::id
    integer,intent(in)::file
    integer code
    code=key_code(id,file)
    j=fn_names%heads(iand(code,ubound(fn_names%heads,1)))
    do while(j>0)
      if(fn_names%codes(j)==code.and.functions(j)%unit_id==file)then
        if(functions(j)%name==id)return
      end if
      j=fn_names%previous(j)
    end do
  end function

  logical function name_start(c)
    character,intent(in)::c
    name_start=(c>='a'.and.c<='z').or.(c>='A'.and.c<='Z').or.c=='_'
  end function

  logical function name_part(c)
    character,intent(in)::c
    name_part=name_start(c).or.(c>='0'.and.c<='9')
  end function
