! Query the first device visible to this process via the CUDA Driver API.
program fpp_device_info
  use iso_c_binding
  use iso_fortran_env, only: error_unit
  implicit none
  interface
    integer(c_int) function init(flags) bind(c,name="cuInit")
      import
      integer(c_int),value :: flags
    end function
    integer(c_int) function version(number) bind(c,name="cuDriverGetVersion")
      import
      integer(c_int) :: number
    end function
    integer(c_int) function first(device,ordinal) bind(c,name="cuDeviceGet")
      import
      integer(c_int) :: device
      integer(c_int),value :: ordinal
    end function
    integer(c_int) function attr(value,key,device) bind(c,name="cuDeviceGetAttribute")
      import
      integer(c_int) :: value
      integer(c_int),value :: key,device
    end function
    integer(c_int) function query_name(name,length,device) bind(c,name="cuDeviceGetName")
      import
      character(c_char) :: name(*)
      integer(c_int),value :: length,device
    end function
  end interface
  integer(c_int), parameter :: compute_major=75, compute_minor=76
  integer(c_int) :: device,driver,major,minor
  integer :: n
  character(256,kind=c_char) :: name
  name=c_null_char
  call check(init(0_c_int),"cuInit")
  call check(version(driver),"cuDriverGetVersion")
  call check(first(device,0_c_int),"cuDeviceGet")
  call check(attr(major,compute_major,device),"compute capability major")
  call check(attr(minor,compute_minor,device),"compute capability minor")
  call check(query_name(name,len(name,kind=c_int),device),"cuDeviceGetName")
  n=index(name,c_null_char)-1
  if(n<1.or.driver<1.or.major<1.or.minor<0.or.minor>9)error stop "invalid device identity"
  print '(a,i0)',"DRIVER_API ",driver
  print '(a,i0,i0)',"TARGET sm_",major,minor
  print '(a,a)',"DEVICE ",name(:n)
contains
  subroutine check(rc,which)
    integer(c_int),intent(in) :: rc
    character(*),intent(in) :: which
    if(rc/=0)then
      write(error_unit,'(a,1x,i0)')which,rc
      error stop "CUDA device unavailable"
    end if
  end subroutine
end program
