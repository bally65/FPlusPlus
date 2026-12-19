! Accept only the tested byte layouts. The benchmark additionally hashes the
! entire weights file once before timing. Run on immutable, trusted local files.
module qwen_metadata
  use iso_c_binding
  implicit none
  private
  public :: check_header, check_config, check_bpe
  integer, save :: layout=0
  character(64),parameter :: configurations(3) = [ &
    "15D3AC26C043AE477273ED5802EE0F0B33BB14F18C9D3DD70910C02D906E3F1F", &
    "507A6701220524EB8B283425BF0856A9AE4F21F4052E563896DDD668994B1DC7", &
    "E5485285FD7E289E76E9CFFA112F6DC2E3426519082F7DB9B69041589F81A218"]
  character(64),parameter :: headers(3) = [ &
    "B20D67EBFA11F5B02F3442BBA3B9261D56F17608C5907C242900991EC8F2000F", &
    "843F548FD4F49C526022CB76C60C762ADC74374621D9B426C5674CE663EE02E6", &
    "715D4BEBF05733517CFC7DB9C5CE11532C40A05D5477E9D2BDB8FA38F9A66EA9"]
  integer(c_int64_t),parameter :: sizes(3)=[335450584_8,968080210_8,4607835174_8]
  interface
    function sha256(input,n,output) result(p) bind(c,name="CC_SHA256")
      import
      character(c_char),intent(in) :: input(*)
      integer(c_int),value :: n
      integer(c_int8_t),intent(out) :: output(*)
      type(c_ptr) :: p
    end function
  end interface
contains
  function hex(s) result(digest)
    character(*),intent(in) :: s
    character(64) :: digest
    integer(c_int8_t) :: b(32)
    type(c_ptr) :: p
    p=sha256(s,len(s),b)
    if (.not.c_associated(p)) error stop 'digest failed'
    write(digest,'(32Z2.2)') b
  end function
  subroutine check_config(cfg)
    character(*),intent(in) :: cfg
    layout=findloc(configurations,hex(cfg),dim=1)
    if (layout==0) error stop 'unsupported Qwen3 configuration digest'
  end subroutine
  subroutine check_header(header,file_bytes)
    character(*),intent(in) :: header
    integer(c_int64_t),intent(in) :: file_bytes
    if (layout==0) error stop 'missing configuration'
    if (file_bytes/=sizes(layout)) error stop 'wrong safetensors file size'
    if (hex(header)/=headers(layout)) error stop 'unsupported tensor shape, dtype or offset'
  end subroutine
  subroutine check_bpe(dir)
    character(*),intent(in) :: dir
    integer :: f,rc
    integer(c_int64_t) :: n
    character(:),allocatable :: data
    open(newunit=f,file=dir//'/merges.txt',access='stream',form='unformatted',action='read',status='old',iostat=rc)
    if (rc/=0) error stop 'merges.txt unavailable'
    inquire(unit=f,size=n)
    if (n/=1671853) error stop 'wrong BPE data size'
    allocate(character(n)::data)
    read(f) data
    close(f)
    if (hex(data)/="8831E4F1A044471340F7C0A83D7BD71306A5B867E95FD870F74D0C5308A904D5") error stop 'unsupported BPE digest'
  end subroutine
end module
