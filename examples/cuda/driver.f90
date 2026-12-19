! Minimal synchronous CUDA Driver API binding for a fixed F++ kernel.
! The caller must supply a trusted module and exactly matching buffer lengths.
! Every activation retains and pushes a primary context, then restores the
! caller's context. The first error is preserved even on cleanup failure.
module fpp_cuda
  use iso_c_binding
  implicit none
  private
  public :: launch_fplus,infer_mnist,with_primary_context
  interface
    integer(c_int) function init(flags) bind(c,name="cuInit")
      import
      integer(c_int),value :: flags
    end function
    integer(c_int) function device_get(device,ordinal) bind(c,name="cuDeviceGet")
      import
      integer(c_int) :: device
      integer(c_int),value :: ordinal
    end function
    integer(c_int) function retain(context,device) bind(c,name="cuDevicePrimaryCtxRetain")
      import
      type(c_ptr) :: context
      integer(c_int),value :: device
    end function
    integer(c_int) function release(device) bind(c,name="cuDevicePrimaryCtxRelease_v2")
      import
      integer(c_int),value :: device
    end function
    integer(c_int) function push(context) bind(c,name="cuCtxPushCurrent_v2")
      import
      type(c_ptr),value :: context
    end function
    integer(c_int) function pop(context) bind(c,name="cuCtxPopCurrent_v2")
      import
      type(c_ptr) :: context
    end function
    integer(c_int) function load_module(mod,file) bind(c,name="cuModuleLoad")
      import
      type(c_ptr) :: mod
      character(c_char),intent(in)::file(*)
    end function
    integer(c_int) function unload(mod) bind(c,name="cuModuleUnload")
      import
      type(c_ptr),value :: mod
    end function
    integer(c_int) function lookup(fn,mod,name) bind(c,name="cuModuleGetFunction")
      import
      type(c_ptr) :: fn
      type(c_ptr),value :: mod
      character(c_char),intent(in) :: name(*)
    end function
    integer(c_int) function reserve(dst,bytes) bind(c,name="cuMemAlloc_v2")
      import
      integer(c_int64_t) :: dst
      integer(c_size_t),value :: bytes
    end function
    integer(c_int) function drop(dst) bind(c,name="cuMemFree_v2")
      import
      integer(c_int64_t),value :: dst
    end function
    integer(c_int) function upload(dst,src,bytes) bind(c,name="cuMemcpyHtoD_v2")
      import
      integer(c_int64_t),value :: dst
      type(c_ptr),value :: src
      integer(c_size_t),value :: bytes
    end function
    integer(c_int) function download(dst,src,bytes) bind(c,name="cuMemcpyDtoH_v2")
      import
      type(c_ptr),value :: dst
      integer(c_int64_t),value :: src
      integer(c_size_t),value :: bytes
    end function
    integer(c_int) function launch(fn,x,y,z,bx,by,bz,shared,stream,params,extra) bind(c,name="cuLaunchKernel")
      import
      type(c_ptr),value :: fn,stream,params,extra
      integer(c_int),value :: x,y,z,bx,by,bz,shared
    end function
    integer(c_int) function sync() bind(c,name="cuCtxSynchronize")
      import
    end function
  end interface
contains
  ! Hold one extra primary-context reference for a group of synchronous
  ! requests. This does not change the caller's current-context stack.
  ! Each request still pushes, pops and releases its own reference.
  integer(c_int) function with_primary_context(ordinal,work) result(rc)
    integer(c_int),intent(in) :: ordinal
    interface
      integer(c_int) function work()
        import c_int
      end function
    end interface
    type(c_ptr) :: context
    integer(c_int) :: gpu,cleanup
    rc=-1
    if(ordinal<0)return
    rc=init(0_c_int)
    if(rc/=0)return
    rc=device_get(gpu,ordinal)
    if(rc/=0)return
    rc=retain(context,gpu)
    if(rc/=0)return
    rc=work()
    cleanup=release(gpu)
    if(rc==0)rc=cleanup
  end function

  integer(c_int) function launch_fplus(file,buffers,bytes,elements,threads,ordinal) result(rc)
    character(*),intent(in) :: file
    type(c_ptr),intent(in) :: buffers(:)
    integer(c_size_t),intent(in) :: bytes(:)
    integer(c_int),intent(in) :: elements,threads,ordinal
    integer(c_int64_t),allocatable,target :: gpu(:)
    type(c_ptr),allocatable,target :: args(:)
    type(c_ptr) context,mod,fn,previous
    integer i,n,m,status,blocks
    rc=-1
    n=size(buffers)
    if(ordinal<0.or.n<2.or.n/=size(bytes).or.n>4096)return
    if(minval(bytes)<1.or.elements<1.or.threads<1.or.threads>1024)return
    if(len_trim(file)<1.or.index(file,c_null_char)/=0)return
    do i=1,n
      if(.not.c_associated(buffers(i)))return
    end do
    allocate(gpu(n),args(n),stat=status)
    if(status/=0)return
    m=0
    blocks=1+(elements-1)/threads
    rc=init(0)
    if(rc/=0)return
    rc=device_get(i,ordinal)
    if(rc/=0)return
    rc=retain(context,i)
    if(rc/=0)return
    rc=push(context)
    if(rc/=0)goto 400
    rc=load_module(mod,trim(file)//c_null_char)
    if(rc/=0)goto 300
    rc=lookup(fn,mod,'fplus'//c_null_char)
    if(rc/=0)goto 200
    do status=1,n
      rc=reserve(gpu(status),bytes(status))
      if(rc/=0)goto 100
      m=status
      args(status)=c_loc(gpu(status))
      if(status==n)cycle
      rc=upload(gpu(status),buffers(status),bytes(status))
      if(rc/=0)goto 100
    end do
    rc=launch(fn,blocks,1,1,threads,1,1,0,c_null_ptr,c_loc(args(1)),c_null_ptr)
    if(rc/=0)goto 100
    rc=sync()
    if(rc/=0)goto 100
    rc=download(buffers(n),gpu(n),bytes(n))
100 do status=m,1,-1
      call preserve(drop(gpu(status)))
    end do
200 call preserve(unload(mod))
300 call preserve(pop(previous))
400 call preserve(release(i))
  contains
    subroutine preserve(code)
      integer(c_int),intent(in)::code
      if(rc==0)rc=code
    end subroutine
  end function
  include 'vision/network.inc'
end module
