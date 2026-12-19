! Local conformance fixture. Never link this file into a CUDA application.
! Only the device API is replaced. The three compute functions are compiled
! from the actual F++ NVVM IR with their thread registers supplied explicitly.
module cpu_driver_fixture
  use iso_c_binding
  implicit none
  private
  public :: expect_status,inspect_calls
  type memory
    real(c_float),pointer,contiguous :: data(:)=>null()
  end type
  type(memory),save::banks(10)
  integer(c_int),target,save::tags(4)=[0,1,2,3]
  integer,save::modules=0,live=0,hits=0,target_call=0,clips=0,dispatches=0,copies=0
  integer,save::held=0
  logical,save::pushed=.false.
  integer,parameter::shape_out(3)=[512,256,10],shape_in(3)=[784,512,256]
  real(c_float),parameter::guard=-72893.0_c_float
  interface
    subroutine thread1(x,y,z,a,b,c,d)bind(c,name='layer1_thread')
      import
      integer(c_int),value::x,y,z
      type(c_ptr),value::a,b,c,d
    end subroutine
    subroutine thread2(x,y,z,a,b,c,d)bind(c,name='layer2_thread')
      import
      integer(c_int),value::x,y,z
      type(c_ptr),value::a,b,c,d
    end subroutine
    subroutine thread3(x,y,z,a,b,c,d)bind(c,name='layer3_thread')
      import
      integer(c_int),value::x,y,z
      type(c_ptr),value::a,b,c,d
    end subroutine
  end interface
contains
  subroutine expect_status(fail_at)
    integer,intent(in)::fail_at
    if(held/=0.or.pushed.or.live/=0.or.modules/=0)error stop 'unfinished previous launch'
    target_call=fail_at
    hits=0;clips=0;dispatches=0;copies=0
  end subroutine

  subroutine inspect_calls(rc,batches,checked,requests,scoped)
    integer,intent(in)::rc,batches
    logical,intent(in)::checked
    integer,intent(in),optional::requests
    logical,intent(in),optional::scoped
    integer i,instances,outer
    instances=1
    outer=0
    if(present(requests))instances=requests
    if(present(scoped))outer=merge(4,0,scoped)
    if(held/=0.or.pushed.or.live/=0.or.modules/=0)error stop 'cleanup missing'
    do i=1,10
      if(associated(banks(i)%data))error stop 'live bank'
    end do
    if(target_call/=0)then
      if(rc/=7300+target_call)error stop 'did not preserve first status'
      return
    end if
    if(rc/=0.or.dispatches/=3*batches.or.clips/=batches)error stop 'unexpected launches or synchronizations'
    if(copies/=6*instances+batches*(2+merge(2,0,checked)))error stop 'extra copies'
    if(hits/=41*instances+outer+batches*(6+merge(2,0,checked)))error stop 'incorrect Driver API call count'
  end subroutine

  integer(c_int) function step()
    hits=hits+1
    step=merge(7300+hits,0,hits==target_call)
  end function

  integer(c_int) function init(flags)bind(c,name='cuInit')
    integer(c_int),value::flags
    if(flags/=0)error stop 'invalid init'
    init=step()
  end function
  integer(c_int) function device_get(d,ordinal)bind(c,name='cuDeviceGet')
    integer(c_int) d
    integer(c_int),value::ordinal
    if(ordinal/=0)error stop 'ordinal'
    device_get=step()
    d=1
  end function
  integer(c_int) function retain(ctx,device)bind(c,name='cuDevicePrimaryCtxRetain')
    type(c_ptr) ctx
    integer(c_int),value::device
    if(device/=1.or.held>=2.or.pushed)error stop 'context'
    retain=step()
    if(retain==0)held=held+1
    ctx=c_loc(tags(1))
  end function
  integer(c_int) function release(device)bind(c,name='cuDevicePrimaryCtxRelease_v2')
    integer(c_int),value::device
    if(held<1.or.pushed.or.device/=1)error stop 'release'
    held=held-1
    release=step()
  end function
  integer(c_int) function push(ctx)bind(c,name='cuCtxPushCurrent_v2')
    type(c_ptr),value::ctx
    if(held<1.or..not.c_associated(ctx,c_loc(tags(1))))error stop 'push'
    push=step()
    if(push==0)pushed=.true.
  end function
  integer(c_int) function pop(ctx)bind(c,name='cuCtxPopCurrent_v2')
    type(c_ptr) ctx
    if(.not.pushed.or.modules/=0.or.live/=0)error stop 'pop'
    ctx=c_loc(tags(1))
    pushed=.false.
    pop=step()
  end function
  integer(c_int) function load_module(mod,file)bind(c,name='cuModuleLoad')
    type(c_ptr)::mod
    character(c_char),intent(in)::file(*)
    character(4096) path
    integer i
    path=''
    do i=1,len(path)
      if(file(i)==c_null_char)exit
      path(i:i)=file(i)
    end do
    if(.not.pushed.or.modules>=3)error stop 'module context'
    if(index(trim(path),'layer'//achar(49+modules)//'.ptx')==0)error stop 'module path'
    load_module=step()
    if(load_module/=0)return
    modules=modules+1
    mod=c_loc(tags(modules+1))
  end function
  integer(c_int) function unload(mod)bind(c,name='cuModuleUnload')
    type(c_ptr),value::mod
    if(live/=0.or.modules<1)error stop 'unload sequence'
    if(.not.c_associated(mod,c_loc(tags(modules+1))))error stop 'unload order'
    modules=modules-1
    unload=step()
  end function
  integer(c_int) function lookup(fn,mod,name)bind(c,name='cuModuleGetFunction')
    type(c_ptr)::fn
    type(c_ptr),value::mod
    character(c_char),intent(in)::name(*)
    if(.not.c_associated(mod,c_loc(tags(modules+1))))error stop 'module handle'
    if(any(name(:6)/=['f','p','l','u','s',c_null_char]))error stop 'entry name'
    fn=mod
    lookup=step()
  end function

  integer(c_int) function reserve(dst,bytes)bind(c,name='cuMemAlloc_v2')
    integer(c_int64_t) dst
    integer(c_size_t),value::bytes
    integer,parameter::sizes(10)=[78400,51200,25600,1000,784*512,512*256,256*10,512,256,10]
    if(.not.pushed.or.modules/=3.or.live>=10)error stop 'allocation capacity'
    if(bytes/=4*sizes(live+1))error stop 'allocation length'
    reserve=step()
    if(reserve/=0)return
    live=live+1
    allocate(banks(live)%data(0:sizes(live)+1))
    banks(live)%data=guard
    dst=live
  end function
  integer(c_int) function drop(dst)bind(c,name='cuMemFree_v2')
    integer(c_int64_t),value::dst
    if(dst/=live.or.live<1)error stop 'allocation order'
    associate(m=>banks(live)%data)
      if(m(0)/=guard.or.m(ubound(m,1))/=guard)error stop 'changed guard'
    end associate
    deallocate(banks(live)%data)
    live=live-1
    drop=step()
  end function
  integer(c_int) function upload(dst,src,bytes)bind(c,name='cuMemcpyHtoD_v2')
    integer(c_int64_t),value::dst
    type(c_ptr),value::src
    integer(c_size_t),value::bytes
    real(c_float),pointer::p(:)
    integer count
    if(dst/=1.and.(dst<5.or.dst>10))error stop 'upload ID'
    count=size(banks(dst)%data)-2
    if(bytes/=4*count)error stop 'upload size'
    upload=step()
    if(upload/=0)return
    copies=copies+1
    call c_f_pointer(src,p,[count])
    banks(dst)%data(1:count)=p
  end function
  integer(c_int) function download(dst,src,bytes)bind(c,name='cuMemcpyDtoH_v2')
    type(c_ptr),value::dst
    integer(c_int64_t),value::src
    integer(c_size_t),value::bytes
    real(c_float),pointer::p(:)
    integer count
    if(src<2.or.src>4.or.clips==0.or.dispatches/=3*clips)error stop 'download state'
    count=size(banks(src)%data)-2
    if(bytes/=4*count)error stop 'download size'
    download=step()
    if(download/=0)return
    copies=copies+1
    call c_f_pointer(dst,p,[count])
    p=banks(src)%data(1:count)
  end function
  integer(c_int) function sync()bind(c,name='cuCtxSynchronize')
    if(dispatches/=3*(clips+1))error stop 'sync before three layers'
    sync=step()
    clips=clips+1
  end function

  integer(c_int) function launch(fn,x,y,z,bx,by,bz,shared,stream,params,extra)bind(c,name='cuLaunchKernel')
    type(c_ptr),value::fn,stream,params,extra
    integer(c_int),value::x,y,z,bx,by,bz,shared
    type(c_ptr),pointer::arg(:)
    integer(c_int64_t),pointer::address
    type(c_ptr) storage(4)
    integer expected(4),j,which,i,b
    which=mod(dispatches,3)+1
    if(.not.c_associated(fn,c_loc(tags(which+1))))error stop 'kernel sequence'
    if(c_associated(extra).or.c_associated(stream).or..not.c_associated(params))error stop 'launch parameters'
    if(y/=1.or.z/=1.or.by/=1.or.bz/=1.or.shared/=0)error stop 'grid dimensions'
    if(bx<1.or.bx>1024)error stop 'invalid block'
    if(x/=(100*shape_out(which)+bx-1)/bx)error stop 'grid'
    call c_f_pointer(params,arg,[4])
    expected=[which,which+4,which+7,which+1]
    do j=1,4
      call c_f_pointer(arg(j),address)
      if(address/=expected(j))error stop 'argument order'
      storage(j)=c_loc(banks(address)%data(1))
    end do
    if(size(banks(expected(1))%data)/=100*shape_in(which)+2)error stop 'activation width'
    launch=step()
    if(launch/=0)return
    dispatches=dispatches+1
    if(target_call/=0)return
    ! Use exactly the emitted grid plus one out-of-bounds lane in a remote block.
    do b=0,x-1
      do i=0,bx-1
        call invoke(i,b)
      end do
    end do
    call invoke(bx-1,huge(1_c_int))
  contains
    subroutine invoke(lane,block)
      integer(c_int),intent(in)::lane,block
      select case(which)
      case(1);call thread1(lane,block,bx,storage(1),storage(2),storage(3),storage(4))
      case(2);call thread2(lane,block,bx,storage(1),storage(2),storage(3),storage(4))
      case(3);call thread3(lane,block,bx,storage(1),storage(2),storage(3),storage(4))
      end select
    end subroutine
  end function
end module
