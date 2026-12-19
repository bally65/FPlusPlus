  function storage_name(ty,p,formal)result(s)
    integer,intent(in)::ty,p
    logical,intent(in)::formal
    character(:),allocatable::s
    integer id
    select case(ty)
    case(0)
      s='real('//str(max(4,p))//')'
    case(1:)
      s='integer('//str(min(ty,16))//')'
    case(ptr_kind)
      s='type(c_ptr)'
    case(text_kind,bytes_kind)
      if(formal)then
        s='character(*)'
      else
        s='character(:),allocatable'
      end if
    case(-38:-11)
      s='type(fpp_store)'
    case(:tensor_key)
      s='type(fpp_tensor)'
    case(tensor_key+1:record_key-1)
      id=record_key-ty
      if(records(id)%enumeration)then
        s='integer(4)'
      else
        s='type(struct'//str(id)//')'
      end if
    case default
      call fail('internal storage type')
    end select
  end function
  subroutine record_declarations()
    integer i,j
    do i=1,nrecords
      associate(spec=>records(i))
        if(spec%enumeration)cycle
        if(spec%interop)then
          call put('type,bind(c) :: struct'//str(i))
        else
          call put('type struct'//str(i))
        end if
        do j=1,spec%n
          call put('  '//storage_name(spec%ty(j),spec%prec(j),.false.)//' :: field'//str(j))
        end do
        call put('end type')
      end associate
    end do
  end subroutine
  subroutine construct_record(i)
    integer,intent(in)::i
    integer id,j,k,m
    character(:),allocatable::dst
    id=record_key-v(i)%ty;k=v(i)%a
    do j=records(id)%n,1,-1
      m=v(k)%b;dst=name(i)//'%field'//str(j)
      if(is_store(m))then
        call put('call store_copy('//ref(m)//','//dst//','//location(i)//')')
      else
        call put(dst//'='//ref(m))
      end if
      k=v(k)%a
    end do
  end subroutine
