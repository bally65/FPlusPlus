  ! Fixed 784 -> 512 -> 256 -> 10 FP32 classifier for the three accompanying
  ! F++ programs. Keep weights and activations resident for every batch.
  ! Callers may request hidden activations to check the complete numerical path.
  integer(c_int) function infer_mnist(files,x,w1,w2,w3,b1,b2,b3,y,threads,ordinal,h1,h2) result(rc)
    character(*),intent(in)::files(:)
    real(c_float),target,contiguous,intent(in)::x(:,:),w1(:,:),w2(:,:),w3(:,:),b1(:),b2(:),b3(:)
    real(c_float),target,contiguous,intent(inout)::y(:,:)
    integer(c_int),intent(in)::threads,ordinal
    real(c_float),target,contiguous,optional,intent(inout)::h1(:,:),h2(:,:)
    integer(c_int),parameter::batch=100,outputs(3)=[512,256,10]
    integer(c_int64_t),target::device(10)
    integer(c_size_t) bytes(10)
    type(c_ptr),target::arguments(4)
    type(c_ptr) context,previous,modules(3),kernels(3),parameters(6)
    integer(c_int) gpu,blocks
    integer i,first,layers,buffers,n
    rc=-1
    if(size(files)/=3.or.ordinal<0.or.threads<1.or.threads>1024)return
    do i=1,3
      if(len_trim(files(i))<1.or.index(files(i),c_null_char)/=0)return
    end do
    if(size(x,1)/=784.or.size(x,2,kind=8)>1000000_8)return
    n=size(x,2)
    if(n<1.or.mod(n,batch)/=0.or.any(shape(y)/=[10,n]))return
    if(any(shape(w1)/=[512,784]).or.any(shape(w2)/=[256,512]).or.any(shape(w3)/=[10,256]))return
    if(any([size(b1),size(b2),size(b3)]/=outputs))return
    if(present(h1))then
      if(any(shape(h1)/=[512,n]))return
    end if
    if(present(h2))then
      if(any(shape(h2)/=[256,n]))return
    end if
    bytes(:4)=int([784,outputs],c_size_t)*int(batch,c_size_t)*c_sizeof(x(1,1))
    ! Some GNU Fortran versions reject c_sizeof on assumed-shape arrays.
    ! All six contiguous arrays use the input element type and have checked shapes.
    bytes(5:)=c_sizeof(x(1,1))*[size(w1,kind=c_size_t),size(w2,kind=c_size_t),size(w3,kind=c_size_t), &
                                size(b1,kind=c_size_t),size(b2,kind=c_size_t),size(b3,kind=c_size_t)]
    parameters=[c_loc(w1),c_loc(w2),c_loc(w3),c_loc(b1),c_loc(b2),c_loc(b3)]
    layers=0
    buffers=0
    rc=init(0_c_int)
    if(rc/=0)return
    rc=device_get(gpu,ordinal)
    if(rc/=0)return
    rc=retain(context,gpu)
    if(rc/=0)return
    rc=push(context)
    if(rc/=0)goto 400
    do i=1,3
      rc=load_module(modules(i),trim(files(i))//c_null_char)
      if(rc/=0)goto 100
      layers=i
      rc=lookup(kernels(i),modules(i),'fplus'//c_null_char)
      if(rc/=0)goto 100
    end do
    do i=1,10
      rc=reserve(device(i),bytes(i))
      if(rc/=0)goto 100
      buffers=i
    end do
    do i=1,6
      rc=upload(device(i+4),parameters(i),bytes(i+4))
      if(rc/=0)goto 100
    end do
    do first=1,n,batch
      rc=upload(device(1),c_loc(x(1,first)),bytes(1))
      if(rc/=0)goto 100
      do i=1,3
        ! Three dependent dispatches on one stream. An activation is the next
        ! layer's input. Do not synchronize or stage between the layers.
        arguments=[c_loc(device(i)),c_loc(device(i+4)),c_loc(device(i+7)),c_loc(device(i+1))]
        blocks=1+(batch*outputs(i)-1)/threads
        rc=launch(kernels(i),blocks,1,1,threads,1,1,0,c_null_ptr,c_loc(arguments(1)),c_null_ptr)
        if(rc/=0)goto 100
      end do
      rc=sync()
      if(rc/=0)goto 100
      rc=download(c_loc(y(1,first)),device(4),bytes(4))
      if(rc/=0)goto 100
      if(present(h1))then
        rc=download(c_loc(h1(1,first)),device(2),bytes(2))
        if(rc/=0)goto 100
      end if
      if(present(h2))then
        rc=download(c_loc(h2(1,first)),device(3),bytes(3))
        if(rc/=0)goto 100
      end if
    end do
100 do i=buffers,1,-1
      call preserve(drop(device(i)))
    end do
    do i=layers,1,-1
      call preserve(unload(modules(i)))
    end do
    call preserve(pop(previous))
400 call preserve(release(gpu))
  contains
    subroutine preserve(code)
      integer(c_int),intent(in)::code
      if(rc==0)rc=code
    end subroutine
  end function
