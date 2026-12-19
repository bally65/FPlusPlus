subroutine fpp_error(message,line)
  use iso_fortran_env,only:error_unit
  character(*),intent(in)::message
  integer,intent(in)::line
  write(error_unit,'(a,i0)') "F++ "//message//" at line ",line
  call fpp_traceback(line)
  flush(error_unit)
  stop 1,quiet=.true.
end subroutine
