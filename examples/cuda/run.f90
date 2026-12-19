program cuda_example
  use iso_c_binding
  use fpp_cuda
  implicit none
  real(c_float),target :: x(13,97),bias(13),y(13,97)
  real(c_float) expected(13,97)
  integer(c_int) rc,trial,j,r
  integer(c_size_t) lengths(3)
  type(c_ptr) addresses(3)
  character(4096) module_path
  call get_command_argument(1,module_path,status=rc)
  if(rc/=0.or.len_trim(module_path)==0)error stop 'expected map.ptx or map.cubin'
  lengths=[c_sizeof(x),c_sizeof(bias),c_sizeof(y)]
  addresses=[c_loc(x),c_loc(bias),c_loc(y)]
  do trial=1,10
    do j=1,13
      bias(j)=real(j-7,4)/16
      do r=1,97
        x(j,r)=real(mod(j*53+r*11+trial*19,127)-63,4)/8
        expected(j,r)=max(0.0_4,x(j,r)*0.125_4-bias(j))
      end do
    end do
    y=-1
    rc=launch_fplus(module_path,addresses,lengths,size(y),128,0)
    if(rc/=0)then
      write(*,'(a,i0)')'Driver status ',rc
      error stop 'CUDA launch failed'
    end if
    if(any(y/=expected))error stop 'GPU results differ'
  end do
  print '(a)', 'PASS 12610 projection values'
end program
