! Link a single, process-scoped Qwen3 session into an F++ program.
! The host controls submission, waiting, EOS and output. Command buffer and
! memory ownership stay here. Every queued command is drained on early EOS.
module fpp_qwen
  use qwen_gpu
  use tokenizer
  use qwen_input
  implicit none
  private
  integer,save :: capacity=0,submitted=0,read_count=0
  logical,save :: loaded=.false.,started=.false.
  type(c_ptr),allocatable,save :: commands(:)
  public :: q_encode,q_open,q_first,q_submit,q_take,q_end,q_ticks
contains
  integer(c_int32_t) function q_open(limit) bind(c,name="fpp_q_open")
    integer(c_int32_t),value :: limit
    integer :: n,slash
    character(:),allocatable :: path
    if (loaded.or..not.allocated(prompt)) error stop 'invalid model initialization'
    if (limit<1.or.limit>4096.or.size(prompt)>4096) error stop 'context exceeds capacity'
    capacity=limit
    call get_command_argument(0,length=n)
    allocate(character(n)::path)
    call get_command_argument(0,path)
    slash=index(path,'/',back=.true.)
    call gpu_init(path(:slash)//'qwen_kernels.metallib')
    chunk=min(1024,128*((size(prompt)+127)/128))
    call load_model(directory,size(prompt)+limit)
    allocate(commands(limit))
    commands=c_null_ptr
    call warmup()
    loaded=.true.
    q_open=n_layer
  end function

  integer(c_int32_t) function q_first(split) bind(c,name="fpp_q_first")
    integer(c_int32_t),value :: split
    integer :: word,n,i
    if (.not.loaded.or.started) error stop 'bad prefill phase'
    n=size(prompt)
    if (split==1) then
      do i=1,n-1,chunk
        call forward_batch(prompt(i:min(i+chunk-1,n-1)),i-1,.false.,verify_scratch)
      end do
      call forward(prompt(n),n-1,.true.,verify_scratch)
      word=maxloc(verify_scratch,dim=1)-1
    else if (split==0) then
      call prefill(prompt,0,word)
    else
      error stop 'unknown prefill mode'
    end if
    p_toks(1)=word
    started=.true.
    q_first=word
  end function

  integer(c_int32_t) function q_submit(slot,position) bind(c,name="fpp_q_submit")
    integer(c_int32_t),value :: slot,position
    if (.not.started.or.slot/=submitted.or.slot/=read_count) error stop 'queue order'
    if (slot+1>=capacity.or.position/=size(prompt)+slot) error stop 'invalid KV position'
    tok_slot=slot
    amax_slot=slot+1
    async_step=.true.
    call forward(0,position,.true.,verify_scratch)
    async_step=.false.
    tok_slot=-1
    amax_slot=-1
    commands(slot+1)=g_last
    submitted=submitted+1
    q_submit=submitted
  end function

  integer(c_int32_t) function q_take(slot) bind(c,name="fpp_q_take")
    integer(c_int32_t),value :: slot
    if (.not.started.or.slot/=read_count.or.slot>submitted) error stop 'invalid completion order'
    if (slot>0) then
      call finish_step(commands(slot))
      commands(slot)=c_null_ptr
    end if
    q_take=p_toks(slot+1)
    if (q_take<0.or.q_take>=n_vocab) error stop 'token out of range'
    read_count=read_count+1
  end function

  integer(c_int32_t) function q_end(count,mode) bind(c,name="fpp_q_end")
    integer(c_int32_t),value :: count,mode
    integer :: i
    if (.not.allocated(prompt).or.count/=read_count) error stop 'incorrect generation length'
    if (count>0) then
      do i=count,submitted
        if (c_associated(commands(i))) call finish_step(commands(i))
        commands(i)=c_null_ptr
      end do
    end if
    if (mode==0) then
      write(*,'(A,*(1X,I0))') 'prompt',prompt
      if (count>0) write(*,'(A,*(1X,I0))') 'output',p_toks(:count)
    else if (mode==1.and.count>0) then
      call print_text(p_toks(:count))
    end if
    q_end=count
  end function
end module
