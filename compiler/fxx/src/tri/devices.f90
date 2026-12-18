! Metal / Core ML calls with exact Objective-C signatures on arm64 macOS.
module devices
  use objc_rt
  implicit none
  private
  public :: shared_views,metal_shared
  logical,save::fp32_path=.false.
  real(c_float),pointer,save::gpu_weight(:,:)
  public :: setup_devices,metal_rows,ane_rows,pushpool,poppool
  abstract interface
    function oneint(o,s,n)bind(c)
      import
      type(c_ptr),value::o,s
      integer(c_long),value::n
      type(c_ptr)::oneint
    end function
    subroutine setint(o,s,n)bind(c)
      import
      type(c_ptr),value::o,s
      integer(c_long),value::n
    end subroutine
    function arrobj(o,s,p,n)bind(c)
      import
      type(c_ptr),value::o,s,p
      integer(c_long),value::n
      type(c_ptr)::arrobj
    end function
    function initarray(o,s,p,n,e)bind(c)
      import
      type(c_ptr),value::o,s,p,e
      integer(c_long),value::n
      type(c_ptr)::initarray
    end function
    function number(o,s)bind(c)
      import
      type(c_ptr),value::o,s
      integer(c_long)::number
    end function
  end interface
  interface
    function pushpool()bind(c,name='objc_autoreleasePoolPush')
      import
      type(c_ptr)::pushpool
    end function
    subroutine poppool(p)bind(c,name='objc_autoreleasePoolPop')
      import
      type(c_ptr),value::p
    end subroutine
  end interface
  procedure(oneint),pointer::geti
  procedure(setint),pointer::seti
  procedure(arrobj),pointer::arr
  procedure(initarray),pointer::multi
  procedure(number),pointer::num
  type(c_ptr),save::model,provider,dev,queue,pso,buffers(4)
  real(c_float),pointer,save::ani(:,:),gpu_in(:,:),gpu_out(:,:)
  integer(c_int),pointer,save::dims(:)
  integer,save::m,k,n,h
contains
  subroutine check(p,desc)
    type(c_ptr),intent(in)::p
    character(*),intent(in)::desc
    if(.not.c_associated(p))error stop desc
  end subroutine
  function url(path)
    character(*),intent(in)::path
    type(c_ptr)::url
    url=msg_p(cls('NSURL'),sel('fileURLWithPath:'),nsstring(trim(path)))
  end function
  function allocbuf(size)result(b)
    integer,intent(in)::size
    type(c_ptr)::b
    b=msg_ll(dev,sel('newBufferWithLength:options:'),4_c_long*size,0_c_long)
    call check(b,'Metal allocation')
  end function
  subroutine setup_devices(dir,w,rows,ane,strict)
    logical,optional,intent(in)::strict
    character(*),intent(in)::dir
    real(c_float),intent(in)::w(:,:)
    integer,intent(in)::rows,ane
    real(c_float),pointer::wt(:,:)
    type(c_ptr),target::err,axes(4)
    type(c_ptr)::config,shape,x,dictionary,lib,fn
    type(c_funptr)::fp
    integer(c_long)::sz(4)
    integer::j
    n=size(w,1);k=size(w,2);m=rows;h=ane
    fp32_path=.false.
    if(present(strict))fp32_path=strict
    call objc_init()
    fp=dlsym(transfer(-2_c_intptr_t,c_null_ptr),'objc_msgSend'//c_null_char)
    call c_f_procpointer(fp,geti);call c_f_procpointer(fp,seti)
    call c_f_procpointer(fp,arr);call c_f_procpointer(fp,multi);call c_f_procpointer(fp,num)
    config=msg(cls('MLModelConfiguration'),sel('new'))
    call check(config,'Core ML unavailable')
    call seti(config,sel('setComputeUnits:'),3_c_long)
    err=c_null_ptr
    model=msg_ppp(cls('MLModel'),sel('modelWithContentsOfURL:configuration:error:'), &
                  url(dir//'/fxproj.mlmodelc'),config,c_loc(err))
    call check(model,'Core ML model loading')
    sz=[1,h,1,k]
    do j=1,4
      axes(j)=geti(cls('NSNumber'),sel('numberWithLong:'),sz(j))
    end do
    shape=arr(cls('NSArray'),sel('arrayWithObjects:count:'),c_loc(axes),4_c_long)
    x=multi(msg(cls('MLMultiArray'),sel('alloc')),sel('initWithShape:dataType:error:'),shape,65568_c_long,c_loc(err))
    call check(x,'Core ML input')
    call layout(x,k)
    call c_f_pointer(msg(x,sel('dataPointer')),ani,[k,h])
    dictionary=msg_pp(cls('NSDictionary'),sel('dictionaryWithObject:forKey:'),x,nsstring('x'))
    provider=msg_pp(msg(cls('MLDictionaryFeatureProvider'),sel('alloc')), &
                    sel('initWithDictionary:error:'),dictionary,c_loc(err))
    call check(provider,'Core ML provider')
    dev=MTLCreateSystemDefaultDevice();call check(dev,'Metal device')
    queue=msg(dev,sel('newCommandQueue'));call check(queue,'Metal queue')
    lib=msg_pp(dev,sel('newLibraryWithURL:error:'),url(dir//'/gpu.metallib'),c_loc(err))
    call check(lib,'Metal library')
    fn=msg_p(lib,sel('newFunctionWithName:'),nsstring(trim(merge('k_f32 ','k_nax4',fp32_path))))
    call check(fn,'Metal kernel')
    pso=msg_pp(dev,sel('newComputePipelineStateWithFunction:error:'),fn,c_loc(err))
    call check(pso,'Metal pipeline')
    buffers=[allocbuf(m*k),allocbuf(n*k),allocbuf(m*n),allocbuf(3)]
    call c_f_pointer(msg(buffers(1),sel('contents')),gpu_in,[k,m])
    call c_f_pointer(msg(buffers(2),sel('contents')),wt,[k,n])
    call c_f_pointer(msg(buffers(3),sel('contents')),gpu_out,[n,m])
    call c_f_pointer(msg(buffers(4),sel('contents')),dims,[3])
    if(fp32_path)then
      call c_f_pointer(msg(buffers(2),sel('contents')),gpu_weight,[n,k])
      gpu_weight=w
    else
      wt=transpose(w)
    end if
    dims=[m,n,k]
  end subroutine
  subroutine layout(x,channels)
    type(c_ptr),intent(in)::x
    integer,intent(in)::channels
    type(c_ptr)::strides,shape
    integer::j
    integer(c_long)::sizes(4)
    sizes=[1,h,1,channels]
    if(num(x,sel('dataType'))/=65568)error stop 'ML array precision'
    shape=msg(x,sel('shape'))
    if(num(shape,sel('count'))/=4)error stop 'ML rank'
    do j=1,4
      if(num(geti(shape,sel('objectAtIndex:'),int(j-1,c_long)),sel('longValue'))/=sizes(j))error stop 'ML shape'
    end do
    strides=msg(x,sel('strides'))
    if(num(geti(strides,sel('objectAtIndex:'),3_c_long),sel('longValue'))/=1)error stop 'ML noncontiguous'
    if(num(geti(strides,sel('objectAtIndex:'),1_c_long),sel('longValue'))/=channels)error stop 'ML padded rows'
  end subroutine
  subroutine ane_rows(x,y)
    real(c_float),contiguous,intent(in)::x(:,:)
    real(c_float),contiguous,intent(out)::y(:,:)
    type(c_ptr)::pred,res,arrout,pool
    type(c_ptr),target::err
    real(c_float),pointer::r(:,:)
    pool=pushpool()
    err=c_null_ptr
    ani=x
    pred=msg_pp(model,sel('predictionFromFeatures:error:'),provider,c_loc(err))
    call check(pred,'Core ML prediction')
    res=msg_p(pred,sel('featureValueForName:'),nsstring('result'))
    arrout=msg(res,sel('multiArrayValue'));call check(arrout,'Core ML result')
    call layout(arrout,n)
    call c_f_pointer(msg(arrout,sel('dataPointer')),r,[n,h])
    y=r
    call poppool(pool)
  end subroutine
  subroutine metal_rows(x,y)
    real(c_float),contiguous,intent(in)::x(:,:)
    real(c_float),contiguous,intent(out)::y(:,:)
    if(fp32_path)error stop 'use shared dispatch'
    gpu_in(:,:size(x,2))=x
    call launch(size(x,2))
    y=gpu_out(:,:size(x,2))
  end subroutine
  subroutine shared_views(x,w,y)
    real(c_float),pointer,contiguous,intent(out)::x(:,:),w(:,:),y(:,:)
    if(.not.fp32_path)error stop 'shared views require FP32 mode'
    call c_f_pointer(msg(buffers(1),sel('contents')),x,[k,m])
    call c_f_pointer(msg(buffers(2),sel('contents')),w,[n,k])
    call c_f_pointer(msg(buffers(3),sel('contents')),y,[n,m])
  end subroutine
  subroutine metal_shared(rows)
    integer,intent(in)::rows
    if(.not.fp32_path.or.rows<1.or.rows>m.or.mod(rows,16)/=0)error stop 'invalid GPU range'
    call launch(rows)
  end subroutine
  subroutine launch(rows)
    integer,intent(in)::rows
    type(c_ptr)::cmd,enc,pool
    type(MTLSize),target::grid,group
    integer::i
    pool=pushpool()
    dims(1)=rows
    if(fp32_path)then
      grid=MTLSize(n/128,rows/16,1);group=MTLSize(32,2,1)
    else
      grid=MTLSize(n/128,rows/16,1);group=MTLSize(128,1,1)
    end if
    cmd=msg(queue,sel('commandBuffer'));enc=msg(cmd,sel('computeCommandEncoder'))
    call send_pp(enc,sel('setComputePipelineState:'),pso,c_null_ptr)
    do i=1,4
      call send_pll(enc,sel('setBuffer:offset:atIndex:'),buffers(i),0_c_long,int(i-1,c_long))
    end do
    call send_pp(enc,sel('dispatchThreadgroups:threadsPerThreadgroup:'),c_loc(grid),c_loc(group))
    call send(enc,sel('endEncoding'));call send(cmd,sel('commit'));call send(cmd,sel('waitUntilCompleted'))
    if(c_associated(msg(cmd,sel('error'))))error stop 'Metal dispatch failed'
    call poppool(pool)
  end subroutine
end module
