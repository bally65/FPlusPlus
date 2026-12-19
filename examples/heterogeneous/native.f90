! A single inference stream. The input and weights are immutable. Each worker
! owns disjoint outputs and its own scratch. The F++ host joins before merging.
module vision_devices
  use objc_rt
  implicit none
  private
  integer,parameter :: n=10000,features=784,labels=10,block=256
  integer,save :: hidden1=0,hidden2=0
  real(c_float),allocatable,save :: w1(:,:),w2(:,:),w3(:,:),b1(:),b2(:)
  real(c_float),save :: scores(10,n),b3(10)
  real(c_float),allocatable,save :: scratch(:,:),scratch2(:,:)
  real(c_float),pointer,contiguous,save :: images(:,:),gx(:,:),ane_in(:,:)
  integer,save :: rows=0,workers_n=0,patches=0
  logical,save :: ready=.false.,inflight=.false.
  type(c_ptr),save :: model,provider,dev,queue,lib,cmd
  type(c_ptr),save :: data,activations(3),weights(3),bias(3),shapes(3),packed
  type(c_ptr),save :: linear,relu,pack,conv3,pool
  character(:),allocatable,save :: root
  type(c_ptr),save :: result_name
  public :: prepare,fire,finish,run_cpu,run_core,resolve,report,check_conv,thermal
  public :: trace_flush,select_input,verify_labels,features_per_row
  integer,save :: reference(n)=-1
  real(4),allocatable,save :: testset(:,:)
  integer,parameter :: trace_max=32768
  integer(c_int64_t),save :: traces(10,trace_max)=0
  integer,save :: frame=0
  logical,save :: measure=.false.
  interface
    function uptime() bind(c,name='fpp_uptime_ns')
      import
      integer(c_int64_t) :: uptime
    end function
    function thread_ticks() bind(c,name='fpp_thread_ns')
      import
      integer(c_int64_t) :: thread_ticks
    end function
    subroutine sgemm(ta,tb,m,n,k,alpha,a,lda,b,ldb,beta,c,ldc)
      integer,intent(in)::m,n,k,lda,ldb,ldc
      character,intent(in)::ta,tb
      real(4),intent(in)::alpha,beta,a(lda,*),b(ldb,*)
      real(4),intent(inout)::c(ldc,*)
    end subroutine
  end interface
  abstract interface
    function gpu_clock(o,s) bind(c)
      import
      type(c_ptr),value :: o,s
      real(c_double) :: gpu_clock
    end function
    subroutine set_object(o,s,p) bind(c)
      import
      type(c_ptr),value :: o,s,p
    end subroutine
  end interface
  procedure(gpu_clock),pointer :: gpu_time
  procedure(set_object),pointer :: setpso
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
  integer(c_int) function select_input() bind(c,name='fpp_v_select')
    if(.not.allocated(testset).or.inflight)error stop 'held-out inputs unavailable'
    images=testset
    deallocate(testset)
    reference=-1
    select_input=n
  end function

  integer(c_int) function verify_labels(save_labels) bind(c,name='fpp_v_verify')
    integer(c_int),value :: save_labels
    integer pred(n),i
    if(.not.ready.or.inflight)error stop 'cannot validate output'
    do i=1,n
      pred(i)=maxloc(scores(:,i),dim=1)-1
    end do
    if(save_labels==1)reference=pred
    verify_labels=count(reference/=pred)
  end function

  function pipeline(name) result(p)
    character(*),intent(in) :: name
    type(c_ptr) :: p,fn
    type(c_ptr),target :: err
    err=c_null_ptr
    fn=msg_p(lib,sel('newFunctionWithName:'),nsstring(name))
    call check(fn,'missing Metal entry point')
    p=msg_pp(dev,sel('newComputePipelineStateWithFunction:error:'),fn,c_loc(err))
    call check(p,'Metal pipeline failed')
    call send(fn,sel('release'))
  end function

  subroutine load_weights(i,w,b,channels)
    integer,intent(in)::i,channels
    real(c_float),intent(in)::w(:,:),b(:)
    real(c_float),pointer :: t(:,:),u(:)
    integer(c_int),pointer :: d(:)
    integer k,m
    m=size(w,1)
    k=size(w,2)
    if(mod(k,16)/=0.or.channels<m.or.mod(channels,32)/=0)error stop 'invalid projection setup'
    weights(i)=allocbuf(k*channels)
    activations(i)=allocbuf(n*channels)
    bias(i)=allocbuf(channels)
    shapes(i)=allocbuf(2)
    call c_f_pointer(msg(weights(i),sel('contents')),t,[k,channels])
    call c_f_pointer(msg(bias(i),sel('contents')),u,[channels])
    call c_f_pointer(msg(shapes(i),sel('contents')),d,[2])
    t=0;t(:,:m)=transpose(w)
    u=0;u(:m)=b
    d=[k,channels]
  end subroutine

  subroutine ensure_layout(x,channels,stride)
    type(c_ptr),intent(in)::x
    integer,intent(in)::channels
    integer,intent(out)::stride
    type(c_ptr)::shape,strides
    integer sizes(4),j
    sizes=[1,rows,1,channels]
    if(num(x,sel('dataType'))/=65568)error stop 'Core ML interface requires FP32'
    shape=msg(x,sel('shape'))
    if(num(shape,sel('count'))/=4)error stop 'Core ML rank'
    do j=1,4
      if(num(geti(shape,sel('objectAtIndex:'),int(j-1,c_long)),sel('longValue'))/=sizes(j))error stop 'Core ML shape'
    end do
    strides=msg(x,sel('strides'))
    if(num(geti(strides,sel('objectAtIndex:'),3_c_long),sel('longValue'))/=1)error stop 'Core ML last stride'
    stride=int(num(geti(strides,sel('objectAtIndex:'),1_c_long),sel('longValue')))
    if(stride<channels.or.stride>4096)error stop 'Core ML row stride'
  end subroutine

  subroutine init_model(folder)
    character(*),intent(in)::folder
    type(c_ptr)::config,shape,x,dictionary
    type(c_ptr),target :: err,axes(4)
    integer sz(4),j,stride
    config=msg(cls('MLModelConfiguration'),sel('new'))
    call check(config,'Core ML configuration')
    call seti(config,sel('setComputeUnits:'),3_c_long)
    err=c_null_ptr
    model=msg_ppp(cls('MLModel'),sel('modelWithContentsOfURL:configuration:error:'), &
                  url(folder//'/vision.mlmodelc'),config,c_loc(err))
    call check(model,'Core ML could not load vision.mlmodelc')
    call send(model,sel('retain'))
    call send(config,sel('release'))
    sz=[1,rows,1,features]
    do j=1,4
      axes(j)=geti(cls('NSNumber'),sel('numberWithLong:'),int(sz(j),c_long))
    end do
    shape=arr(cls('NSArray'),sel('arrayWithObjects:count:'),c_loc(axes),4_c_long)
    x=multi(msg(cls('MLMultiArray'),sel('alloc')),sel('initWithShape:dataType:error:'),shape,65568_c_long,c_loc(err))
    call check(x,'Core ML input')
    call ensure_layout(x,features,stride)
    if(stride/=features)error stop 'Core ML input padding'
    call c_f_pointer(msg(x,sel('dataPointer')),ane_in,[features,rows])
    dictionary=msg_pp(cls('NSDictionary'),sel('dictionaryWithObject:forKey:'),x,nsstring('x'))
    provider=msg_pp(msg(cls('MLDictionaryFeatureProvider'),sel('alloc')), &
                    sel('initWithDictionary:error:'),dictionary,c_loc(err))
    call check(provider,'Core ML feature provider')
    call send(x,sel('release'))
  end subroutine

  integer(c_int) function prepare(folder,nf,base,nb,split,tracing) bind(c,name='fpp_v_prepare')
    character(c_char),intent(in)::folder(*),base(*)
    integer(c_size_t),value :: nf,nb
    integer(c_int),value :: split,tracing
    integer u,first,slash,chars
    integer(c_int64_t) filesize
    character(:),allocatable :: path,exe
    integer(c_int8_t),allocatable :: bytes(:,:)
    type(c_funptr)::fp
    type(c_ptr),target :: err
    if(ready.or.min(nf,nb)<1.or.max(nf,nb)>4096.or.split<0.or.split>2)error stop 'invalid setup'
    root=transfer(folder(:nf),repeat(' ',int(nf)))
    path=transfer(base(:nb),repeat(' ',int(nb)))
    if(index(root,c_null_char)/=0.or.index(path,c_null_char)/=0)error stop 'invalid path'
    open(newunit=u,file=root//'/rows',status='old',action='read')
    read(u,*)rows
    close(u)
    if(rows<128.or.rows>4096.or.iand(rows,rows-1)/=0)error stop 'invalid ANE size'
    open(newunit=u,file=root//'/vision.bin',status='old',action='read',access='stream',form='unformatted')
    inquire(unit=u,size=filesize)
    select case(filesize)
    case(4*(784*128+128*64+64*10+128+64+10))
      hidden1=128;hidden2=64
    case(4*(784*512+512*256+256*10+512+256+10))
      hidden1=512;hidden2=256
    case default
      error stop 'wrong parameter size'
    end select
    allocate(w1(hidden1,784),w2(hidden2,hidden1),w3(10,hidden2),b1(hidden1),b2(hidden2))
    allocate(scratch(hidden1,block),scratch2(hidden2,block))
    read(u)w1,w2,w3,b1,b2,b3
    close(u)
    measure=tracing/=0
    call objc_init()
    fp=dlsym(transfer(-2_c_intptr_t,c_null_ptr),'objc_msgSend'//c_null_char)
    call c_f_procpointer(fp,geti);call c_f_procpointer(fp,seti)
    call c_f_procpointer(fp,arr);call c_f_procpointer(fp,multi);call c_f_procpointer(fp,num)
    call c_f_procpointer(fp,gpu_time);call c_f_procpointer(fp,setpso)
    pool=pushpool()
    dev=MTLCreateSystemDefaultDevice()
    call check(dev,'Metal default device')
    queue=msg(dev,sel('newCommandQueue'))
    call check(queue,'Metal command queue')
    call get_command_argument(0,length=chars)
    allocate(character(chars)::exe)
    call get_command_argument(0,exe)
    slash=index(exe,'/',back=.true.)
    err=c_null_ptr
    lib=msg_pp(dev,sel('newLibraryWithURL:error:'),url(exe(:slash)//'kernels.metallib'),c_loc(err))
    call check(lib,'Metal kernels.metallib')
    linear=pipeline('vision_linear');relu=pipeline('vision_relu')
    pack=pipeline('vision_pack');conv3=pipeline('vision_conv3')
    data=allocbuf(n*features)
    packed=allocbuf(n*labels)
    call c_f_pointer(msg(data,sel('contents')),images,[features,n])
    call c_f_pointer(msg(packed,sel('contents')),gx,[labels,n])
    call load_weights(1,w1,b1,hidden1)
    call load_weights(2,w2,b2,hidden2)
    call load_weights(3,w3,b3,32)
    first=merge(60000,55000,split==1)
    allocate(bytes(features,n))
    open(newunit=u,file=path//'/images',status='old',action='read',access='stream',form='unformatted')
    inquire(unit=u,size=filesize)
    if(filesize/=70000*features)error stop 'expected MNIST in prepared order'
    if(split==1)then
      read(u,pos=1+first*features)bytes
    else
      read(u,pos=1+first*features)bytes(:,:5000)
      bytes(:,5001:)=bytes(:,:5000)
    end if
    images=real(iand(int(bytes),255),c_float)*(1.0_c_float/255)
    if(split==2)then
      allocate(testset(features,n))
      read(u,pos=1+60000*features)bytes
      testset=real(iand(int(bytes),255),c_float)*(1.0_c_float/255)
    end if
    close(u)
    call init_model(root)
    result_name=nsstring('result')
    call send(result_name,sel('retain'))
    call poppool(pool)
    ready=.true.
    prepare=rows
  end function
  integer(c_int64_t) function features_per_row() bind(c,name='fpp_v_features')
    if(.not.ready)error stop 'load model before estimating staging'
    features_per_row=hidden1+hidden2+32+labels
  end function

  subroutine dispatch(enc,pso,buffers,grids,group)
    type(c_ptr),intent(in) :: enc,pso,buffers(:)
    integer,intent(in) :: grids(2),group
    type(MTLSize),target :: grid,threads
    integer i
    call setpso(enc,sel('setComputePipelineState:'),pso)
    do i=1,size(buffers)
      call send_pll(enc,sel('setBuffer:offset:atIndex:'),buffers(i),0_c_long,int(i-1,c_long))
    end do
    grid=MTLSize(grids(1),grids(2),1)
    threads=MTLSize(group,1,1)
    call send_pp(enc,sel('dispatchThreadgroups:threadsPerThreadgroup:'),c_loc(grid),c_loc(threads))
  end subroutine

  integer(c_int) function fire(batch,tag) bind(c,name='fpp_v_fire')
    integer(c_int),value :: batch,tag
    integer widths(3),i
    type(c_ptr) enc,source
    if(.not.ready.or.inflight.or.batch<0.or.batch>n.or.mod(batch,16)/=0)error stop 'Metal batch size'
    if(tag<0.or.tag>trace_max)error stop 'trace index'
    frame=tag
    workers_n=batch
    fire=0
    if(batch==0)return
    pool=pushpool()
    if(measure.and.frame>0)traces(1,frame)=uptime()
    cmd=msg(queue,sel('commandBuffer'))
    call check(cmd,'Metal command')
    enc=msg(cmd,sel('computeCommandEncoder'))
    call check(enc,'Metal encoder')
    source=data
    widths=[hidden1,hidden2,32]
    do i=1,3
      call dispatch(enc,linear,[source,weights(i),activations(i),shapes(i)],[1,batch/16],widths(i))
      if(i<3)call dispatch(enc,relu,[activations(i),bias(i),shapes(i)],[batch*widths(i)/256,1],256)
      source=activations(i)
    end do
    call dispatch(enc,pack,[activations(3),bias(3),packed],[batch/16,1],160)
    call send(enc,sel('endEncoding'))
    call send(cmd,sel('commit'))
    inflight=.true.
    if(measure.and.frame>0)traces(2,frame)=uptime()
    fire=batch
  end function

  integer(c_int) function finish() bind(c,name='fpp_v_finish')
    if(inflight)then
      call send(cmd,sel('waitUntilCompleted'))
      if(c_associated(msg(cmd,sel('error'))))error stop 'Metal execution error'
      if(measure.and.frame>0)then
        traces(3,frame)=nint(gpu_time(cmd,sel('GPUStartTime'))*1d9,8)
        traces(4,frame)=nint(gpu_time(cmd,sel('GPUEndTime'))*1d9,8)
      end if
      scores(:,:workers_n)=gx(:,:workers_n)
      call poppool(pool)
      inflight=.false.
    end if
    finish=workers_n
  end function

  integer(c_int) function run_core(offset,count,tag) bind(c,name='fpp_v_core')
    integer(c_int),value :: offset,count,tag
    type(c_ptr),target :: err
    type(c_ptr) local,pred,result,out
    real(c_float),pointer :: y(:,:)
    integer first,m,stride
    if(.not.ready.or.min(offset,count)<0.or.offset>n-count.or.tag<0.or.tag>trace_max)error stop 'Core ML range'
    if(measure.and.tag>0)traces(5,tag)=uptime()
    do first=offset+1,offset+count,rows
      local=pushpool()
      m=min(rows,offset+count-first+1)
      ane_in(:,:m)=images(:,first:first+m-1)
      if(m<rows)ane_in(:,m+1:)=0
      err=c_null_ptr
      pred=msg_pp(model,sel('predictionFromFeatures:error:'),provider,c_loc(err))
      call check(pred,'Core ML inference')
      result=msg_p(pred,sel('featureValueForName:'),result_name)
      out=msg(result,sel('multiArrayValue'))
      call check(out,'Core ML output')
      call ensure_layout(out,labels,stride)
      call c_f_pointer(msg(out,sel('dataPointer')),y,[stride,rows])
      scores(:,first:first+m-1)=y(:labels,:m)
      call poppool(local)
    end do
    if(measure.and.tag>0)traces(6,tag)=uptime()
    run_core=count
  end function

  subroutine dense(x,w,b,y,activate)
    real(4),contiguous,intent(in) :: x(:,:),w(:,:),b(:)
    real(4),contiguous,intent(out) :: y(:,:)
    logical,intent(in) :: activate
    integer j
    call sgemm('N','N',size(y,1),size(y,2),size(x,1),1.0,w,size(w,1),x,size(x,1),0.0,y,size(y,1))
    if(activate)then
      do j=1,size(y,2)
        y(:,j)=max(0.0,y(:,j)+b)
      end do
    else
      do j=1,size(y,2)
        y(:,j)=y(:,j)+b
      end do
    end if
  end subroutine

  subroutine cpu_predict(x,y)
    real(4),contiguous,intent(in) :: x(:,:)
    real(4),contiguous,intent(out) :: y(:,:)
    integer m
    m=size(x,2)
    call dense(x,w1,b1,scratch(:,:m),.true.)
    call dense(scratch(:,:m),w2,b2,scratch2(:,:m),.true.)
    call dense(scratch2(:,:m),w3,b3,y,.false.)
  end subroutine

  integer(c_int) function run_cpu(offset,count,tag) bind(c,name='fpp_v_cpu')
    integer(c_int),value :: offset,count,tag
    integer first,last
    if(.not.ready.or.min(offset,count)<0.or.offset>n-count.or.tag<0.or.tag>trace_max)error stop 'CPU range'
    if(measure.and.tag>0)then
      traces(7,tag)=uptime()
      traces(9,tag)=thread_ticks()
    end if
    do first=offset+1,offset+count,block
      last=min(first+block-1,offset+count)
      call cpu_predict(images(:,first:last),scores(:,first:last))
    end do
    if(measure.and.tag>0)then
      traces(10,tag)=thread_ticks()
      traces(8,tag)=uptime()
    end if
    run_cpu=count
  end function
  ! Re-evaluate small class margins in FP32, after all writers have joined.
  ! This threshold is empirical and is not an error bound.
  integer(c_int) function resolve(rows_accel,margin) bind(c,name='fpp_v_resolve')
    integer(c_int),value :: rows_accel
    real(c_float),value :: margin
    integer ids(block),pending,j,k
    real(4) first,second,s
    real(4),allocatable :: local(:,:),exact(:,:)
    if(.not.ready.or.inflight.or.rows_accel<0.or.rows_accel>n)error stop 'incomplete inference'
    patches=0
    if(rows_accel==0.or.margin<0)then
      resolve=0
      return
    end if
    allocate(local(features,block),exact(labels,block))
    pending=0
    do j=1,rows_accel
      first=-huge(1.0);second=first
      do k=1,labels
        s=scores(k,j)
        if(ibits(transfer(s,0),23,8)==255)error stop 'nonfinite prediction'
        second=max(second,min(first,s))
        first=max(first,s)
      end do
      if(first-second<=margin)then
        pending=pending+1
        ids(pending)=j
        local(:,pending)=images(:,j)
      end if
      if(pending==block.or.(pending>0.and.j==rows_accel))then
        call cpu_predict(local(:,:pending),exact(:,:pending))
        scores(:,ids(:pending))=exact(:,:pending)
        patches=patches+pending
        pending=0
      end if
    end do
    resolve=patches
  end function

  integer(c_int) function report(detail) bind(c,name='fpp_v_report')
    integer(c_int),value :: detail
    integer i,pred(n)
    real(8) check_value
    if(.not.ready.or.inflight)error stop 'cannot read result'
    do i=1,n
      pred(i)=maxloc(scores(:,i),dim=1)-1
    end do
    if(detail/=0)then
      check_value=sum(real(scores,8))
      write(*,'(a,1x,i0,1x,es24.15)')'rechecked',patches,check_value
      write(*,'(a,1x,10000i1)')'classes',pred
    end if
    report=sum(pred)
  end function

  integer(c_int) function thermal() bind(c,name='fpp_v_thermal')
    type(c_ptr) p,info
    p=pushpool()
    info=msg(cls('NSProcessInfo'),sel('processInfo'))
    thermal=int(num(info,sel('thermalState')))
    call poppool(p)
  end function

  integer(c_int) function trace_flush(count) bind(c,name='fpp_v_trace')
    integer(c_int),value :: count
    integer i
    if(.not.measure.or.count<1.or.count>trace_max)error stop 'no trace'
    do i=1,count
      write(*,'(a,11(1x,i0))') 'frame',i,traces(:,i)
    end do
    trace_flush=count
  end function

  integer(c_int) function check_conv() bind(c,name='fpp_v_conv')
    type(c_ptr) t(5),local,c,e
    real(c_float),pointer :: w(:,:),b(:),y(:,:)
    integer(c_int),pointer :: shape(:)
    real(c_float) val
    integer i,j,z,r,s,k,row,col,n_bad,ix,iy
    if(.not.ready.or.inflight)error stop 'convolution test phase'
    local=pushpool()
    t=[data,allocbuf(9*4),allocbuf(4),allocbuf(784*32*4),allocbuf(3)]
    call c_f_pointer(msg(t(2),sel('contents')),w,[9,4])
    call c_f_pointer(msg(t(3),sel('contents')),b,[4])
    call c_f_pointer(msg(t(4),sel('contents')),y,[4,784*32])
    call c_f_pointer(msg(t(5),sel('contents')),shape,[3])
    shape=[28,28,4]
    w=reshape([(real(mod(j*29,11)-5)/8.0,j=1,36)],[9,4])
    b=[-0.5,0.0,0.25,0.125]
    c=msg(queue,sel('commandBuffer'));e=msg(c,sel('computeCommandEncoder'))
    call dispatch(e,conv3,t,[784*32*4/256,1],256)
    call send(e,sel('endEncoding'))
    call send(c,sel('commit'));call send(c,sel('waitUntilCompleted'))
    if(c_associated(msg(c,sel('error'))))error stop 'convolution command failed'
    n_bad=0
    do z=1,32
      do i=0,783
        row=i/28
        col=mod(i,28)
        do k=1,4
          val=b(k)
          do r=0,2
            do s=0,2
              iy=row+r-1;ix=col+s-1
              if(iy<0.or.iy>=28.or.ix<0.or.ix>=28)cycle
              val=val+images(iy*28+ix+1,z)*w(r*3+s+1,k)
            end do
          end do
          if(.not.(abs(max(0.0,val)-y(k,(z-1)*784+i+1))<=1e-6))n_bad=n_bad+1
        end do
      end do
    end do
    do j=2,5
      call send(t(j),sel('release'))
    end do
    call poppool(local)
    check_conv=n_bad
  end function
end module
