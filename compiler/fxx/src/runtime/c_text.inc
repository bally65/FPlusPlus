! A returned C string is borrowed and must remain valid until this copy ends.
subroutine fpp_from_c(p,line,s)
  type(c_ptr),value::p
  integer,intent(in)::line
  character(:),allocatable,intent(out)::s
  character(kind=c_char),pointer::raw(:)
  integer(c_size_t)n
  integer j
  interface
    function count_to_zero(value,limit)bind(c,name='strnlen')result(k)
      import c_size_t,c_ptr
      type(c_ptr),value::value
      integer(c_size_t),value::limit
      integer(c_size_t)k
    end function
  end interface
  if(.not.c_associated(p))call fpp_error('null C string',line)
  n=count_to_zero(p,int(fpp_text_max,c_size_t)+1)
  if(n>fpp_text_max)call fpp_error('C string exceeds text limit',line)
  allocate(character(n)::s)
  if(n>0)then
    call c_f_pointer(p,raw,[int(n)])
    do j=1,int(n)
      s(j:j)=raw(j)
    end do
  end if
  call validate_utf8(s,line)
end subroutine
