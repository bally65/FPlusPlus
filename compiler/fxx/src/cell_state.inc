  recursive logical function supported_type(ty)result(ok)
    integer,intent(in)::ty
    integer id,j
    ok=ty/=ptr_kind
    if(ty>=record_key.or.ty<=tensor_key)return
    id=record_key-ty
    if(records(id)%enumeration)return
    if(records(id)%callable.or.records(id)%contract)then
      ok=.false.;return
    end if
    do j=1,records(id)%n
      if(.not.supported_type(records(id)%ty(j)))then
        ok=.false.;return
      end if
    end do
  end function

  logical function supported_cell_value(k)result(ok)
    integer,intent(in)::k
    ok=supported_type(v(k)%ty)
    if(v(k)%d(1)>0.and.v(k)%ty/=0)ok=.false.
  end function

  recursive subroutine free_fields(x)
    type(scalar),intent(inout)::x
    integer j
    if(.not.associated(x%field))return
    do j=1,size(x%field)
      call free_fields(x%field(j))
    end do
    deallocate(x%field)
    nullify(x%field)
  end subroutine

  recursive subroutine duplicate_value(x,y,row)
    type(scalar),intent(in)::x
    type(scalar),intent(inout)::y
    integer,intent(in)::row
    integer j
    y%number=x%number;y%value=x%value
    if(allocated(x%s))y%s=x%s
    if(allocated(x%table))then
      allocate(y%table)
      call store_copy(x%table,y%table,row)
    end if
    if(allocated(x%array))then
      allocate(y%array)
      call tensor_copy(x%array,y%array,row)
    end if
    if(associated(x%field))then
      allocate(y%field(size(x%field)))
      do j=1,size(x%field)
        call duplicate_value(x%field(j),y%field(j),row)
      end do
    end if
  end subroutine

  subroutine record_step(i,a,row)
    integer,intent(in)::i,a,row
    integer k,id,j
    select case(v(i)%op)
    case('construct')
      id=record_key-v(i)%ty
      allocate(data(i)%field(records(id)%n))
      k=a
      do j=records(id)%n,1,-1
        call duplicate_value(data(v(k)%b),data(i)%field(j),row)
        k=v(k)%a
      end do
    case('member')
      id=record_key-v(a)%ty
      if(records(id)%is_result.and.aux(i)==3)then
        if(data(a)%field(1)%number==0)call fpp_error('value of failed Result',row)
      end if
      call duplicate_value(data(a)%field(aux(i)),data(i),row)
    case('enum')
      data(i)%number=v(i)%ival
    end select
  end subroutine

  recursive subroutine cell_value(fd,z,ty,p,writing)
    type(scalar),intent(inout)::z
    integer,intent(in)::fd,ty,p
    logical,intent(in)::writing
    integer j,h,storage
    integer(1) i1
    integer(2) i2
    integer(4) i4
    integer(8) i8
    real(4) r4
    integer,allocatable::dims(:)
    storage=ty
    if(ty<=tensor_key)then
      if(writing)then
        write(fd)z%array%dims
      else
        allocate(dims((tensor_key-ty)/2))
        read(fd)dims
        allocate(z%array)
        call tensor_allocate(z%array,int(dims,8),p,0)
      end if
      call array_payload(fd,z%array,p,writing)
      return
    else if(ty<record_key)then
      h=record_key-ty
      if(.not.records(h)%enumeration)then
        if(.not.writing)allocate(z%field(records(h)%n))
        do j=1,records(h)%n
          if(records(h)%is_result.and.j==3)then
            if(z%field(1)%number==0)cycle
          end if
          call cell_value(fd,z%field(j),records(h)%ty(j),records(h)%prec(j),writing)
        end do
        return
      end if
      storage=4
    end if
    if(ty==text_kind.or.ty==bytes_kind)then
      if(writing)then
        call checkpoint_string(fd,z%s)
      else
        call restore_string(fd,z%s)
      end if
    else if(ty<=-11.and.ty>=-38)then
      if(writing)then
        call checkpoint_store(fd,z%table)
      else
        allocate(z%table)
        call restore_store(fd,z%table,-ty)
      end if
    else if(writing)then
      select case(storage)
      case(1);write(fd)int(z%number,1)
      case(2);write(fd)int(z%number,2)
      case(4);write(fd)int(z%number,4)
      case(8);write(fd)int(z%number,8)
      case(17:);write(fd)z%number
      case default
        if(p==4)then
          write(fd)real(z%value,4)
        else
          write(fd)z%value
        end if
      end select
    else
      select case(storage)
      case(1);read(fd)i1;z%number=i1
      case(2);read(fd)i2;z%number=i2
      case(4);read(fd)i4;z%number=i4
      case(8);read(fd)i8;z%number=i8
      case(17:);read(fd)z%number
      case default
        if(p==4)then
          read(fd)r4;z%value=r4
        else
          read(fd)z%value
        end if
      end select
    end if
  end subroutine

  subroutine array_payload(fd,x,p,writing)
    integer,intent(in)::fd,p
    type(fpp_tensor),intent(inout)::x
    logical,intent(in)::writing
    if(writing)then
      if(p==8)then
        write(fd)x%x8
      else
        write(fd)x%x4
      end if
    else
      if(p==8)then
        read(fd)x%x8
      else
        read(fd)x%x4
      end if
    end if
  end subroutine
