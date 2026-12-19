! The caller promises that p points to n readable bytes during this copy.
recursive subroutine fpp_bytes_copy(p,n,line,output)
  type(c_ptr),intent(in)::p
  integer(8),intent(in)::n
  integer,intent(in)::line
  character(:),allocatable,intent(out)::output
  character(kind=c_char),pointer::raw(:)
  integer j,rc
  if(n<0.or.n>fpp_text_max)call fpp_error('C buffer length',line)
  if(n>0.and..not.c_associated(p))call fpp_error('null C buffer',line)
  allocate(character(n)::output,stat=rc)
  if(rc/=0)call fpp_error('C buffer copy allocation',line)
  if(n==0)return
  call c_f_pointer(p,raw,[int(n)])
  do j=1,int(n)
    output(j:j)=raw(j)
  end do
end subroutine
