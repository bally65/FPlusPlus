! Host-side prompt encoding shared by the native and optional MLX targets.
module qwen_input
  use iso_c_binding
  use tokenizer
  use qwen_metadata
  implicit none
  private
  integer(c_int32_t),allocatable,target,save,public :: prompt(:)
  character(:),allocatable,save,public :: directory
  public :: q_ticks,q_encode,check_files
contains
  integer(c_int64_t) function q_ticks() bind(c,name="fpp_q_ticks")
    integer(c_int64_t) :: count,rate
    call system_clock(count,rate)
    q_ticks=(count/rate)*1000000000_8+mod(count,rate)*1000000000_8/rate
  end function

  integer(c_int32_t) function q_encode(path,n,text,m) bind(c,name="fpp_q_encode")
    character(c_char),intent(in) :: path(*),text(*)
    integer(c_size_t),value :: n,m
    character(:),allocatable :: message
    if (allocated(prompt)) error stop 'one prompt per session'
    if (n<1.or.n>4096.or.m<1.or.m>32768) error stop 'empty or oversized input'
    directory=transfer(path(:n),repeat(" ",int(n)))
    message=transfer(text(:m),repeat(" ",int(m)))
    if (index(directory,c_null_char)/=0.or.index(message,c_null_char)/=0) error stop 'null byte'
    call check_bpe(directory)
    call load_bpe(directory)
    call encode_chat(message,prompt)
    q_encode=size(prompt)
  end function


  subroutine check_files()
    character(:),allocatable :: cfg,metadata
    integer(c_int64_t) :: n,len_header
    integer :: f
    open(newunit=f,file=directory//'/config.json',access='stream',form='unformatted',status='old',action='read')
    inquire(unit=f,size=n)
    if (n<=0.or.n>1048576) error stop 'invalid model configuration'
    allocate(character(n)::cfg)
    read(f) cfg
    close(f)
    call check_config(cfg)
    open(newunit=f,file=directory//'/model.safetensors',access='stream',form='unformatted',status='old',action='read')
    inquire(unit=f,size=n)
    if (n<8) error stop 'truncated safetensors'
    read(f) len_header
    if (len_header<1.or.len_header>1048576.or.len_header>n-8) error stop 'bad tensor header size'
    allocate(character(len_header)::metadata)
    read(f) metadata
    close(f)
    call check_header(metadata,n)
  end subroutine
end module
