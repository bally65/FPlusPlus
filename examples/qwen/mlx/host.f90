! Typed hand-off between the shared tokenizer and the optional MLX operators.
module mlx_input
  use qwen_input
  use tokenizer
  use iso_c_binding
  implicit none
  integer(c_int32_t),save :: generated(4096)
  interface
    integer(c_int32_t) function open_mlx(path,ids,n,limit) bind(c,name="fpp_mx_open")
      import
      character(c_char),intent(in) :: path(*)
      integer(c_int32_t),intent(in) :: ids(*)
      integer(c_int32_t),value :: n,limit
    end function
  end interface
contains
  integer(c_int32_t) function open_session(limit) bind(c,name="fpp_mx_session")
    integer(c_int32_t),value :: limit
    if (.not.allocated(prompt)) error stop 'encode first'
    if (size(prompt)>4096.or.limit<1.or.limit>size(generated)) error stop 'capacity'
    call check_files()
    open_session=open_mlx(directory//'/model.safetensors'//c_null_char,prompt,size(prompt),limit)
  end function

  integer(c_int32_t) function save_token(slot,token) bind(c,name="fpp_mx_save")
    integer(c_int32_t),value :: slot,token
    if (slot<0.or.slot>=size(generated).or.token<0.or.token>=151936) error stop 'model token'
    generated(slot+1)=token
    save_token=token
  end function

  integer(c_int32_t) function display(n,verbose) bind(c,name="fpp_mx_display")
    integer(c_int32_t),value :: n,verbose
    if (n<0.or.n>size(generated)) error stop 'invalid token count'
    if (verbose==0) then
      write(*,'(A,*(1X,I0))') 'prompt',prompt
      if (n>0) write(*,'(A,*(1X,I0))') 'output',generated(:n)
    else
      call print_text(generated(:n))
    end if
    display=n
  end function
end module
