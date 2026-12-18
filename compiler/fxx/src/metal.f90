! Minimal Metal host. All arrays have contiguous FP32 storage. Caller synchronizes once per kernel.
module fplus_metal
  use objc_rt
  use iso_fortran_env,only:error_unit
  implicit none
  private
  public::metal_ready,upload,execute
  type(c_ptr),save::dev,queue,lib,buf(17)
  logical,save::initialized=.false.,ready=.false.
contains
  logical function metal_ready()
    type(c_ptr),target::err
    type(c_ptr)::url
    character(4096)::path
    if(.not.initialized)then
      initialized=.true.
      call objc_init()
      dev=MTLCreateSystemDefaultDevice()
      if(c_associated(dev))then
        queue=msg(dev,sel('newCommandQueue'))
        call get_command_argument(0,path)
        url=msg_p(cls('NSURL'),sel('fileURLWithPath:'),nsstring(trim(path)//'.metallib'))
        err=c_null_ptr
        lib=msg_pp(dev,sel('newLibraryWithURL:error:'),url,c_loc(err))
        ready=c_associated(lib).and.c_associated(queue)
      end if
      if(.not.ready)write(error_unit,'(a)')'F++ Metal unavailable, falling back to CPU'
    end if
    metal_ready=ready
  end function
  subroutine new_buffer(slot,n,x)
    integer,intent(in)::slot,n
    real(c_float),pointer,intent(out)::x(:)
    buf(slot)=msg_ll(dev,sel('newBufferWithLength:options:'),4_c_long*n,0_c_long)
    if(.not.c_associated(buf(slot)))error stop 'Metal allocation failed'
    call c_f_pointer(msg(buf(slot),sel('contents')),x,[n])
  end subroutine
  subroutine upload(slot,x)
    integer,intent(in)::slot
    real(c_float),intent(in)::x(:)
    real(c_float),pointer::p(:)
    call new_buffer(slot,size(x),p)
    p=x
  end subroutine
  subroutine execute(kernel,inputs,y)
    character(*),intent(in)::kernel
    integer,intent(in)::inputs
    real(c_float),intent(out)::y(:)
    type(c_ptr),target::err
    type(c_ptr)::fn,ps,cmd,enc
    type(MTLSize),target::grid,group
    real(c_float),pointer::z(:)
    integer::i
    call new_buffer(inputs+1,size(y),z)
    fn=msg_p(lib,sel('newFunctionWithName:'),nsstring(kernel))
    if(.not.c_associated(fn))error stop 'missing Metal function'
    err=c_null_ptr
    ps=msg_pp(dev,sel('newComputePipelineStateWithFunction:error:'),fn,c_loc(err))
    if(.not.c_associated(ps))error stop 'Metal pipeline creation failed'
    grid=MTLSize(size(y),1,1);group=MTLSize(min(256,size(y)),1,1)
    cmd=msg(queue,sel('commandBuffer'));enc=msg(cmd,sel('computeCommandEncoder'))
    call send_pp(enc,sel('setComputePipelineState:'),ps,c_null_ptr)
    do i=1,inputs+1
      call send_pll(enc,sel('setBuffer:offset:atIndex:'),buf(i),0_c_long,int(i-1,c_long))
    end do
    call send_pp(enc,sel('dispatchThreads:threadsPerThreadgroup:'),c_loc(grid),c_loc(group))
    call send(enc,sel('endEncoding'));call send(cmd,sel('commit'));call send(cmd,sel('waitUntilCompleted'))
    if(c_associated(msg(cmd,sel('error'))))error stop 'Metal dispatch failed'
    y=z
    write(error_unit,'(a,a,a,i0)')'F++ Metal ',kernel,' elements=',size(y)
    do i=1,inputs+1
      call send(buf(i),sel('release'))
    end do
    call send(fn,sel('release'));call send(ps,sel('release'))
  end subroutine
end module
