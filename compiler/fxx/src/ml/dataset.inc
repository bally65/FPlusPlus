  ! Byte image matrix, byte class vector, ordered little-endian uint32 indices.
  ! Keep pixels byte-packed. Expanding only selected rows avoids shuffling a
  ! matrix four times the size. Conversion is charged to each measured batch.
  integer(c_int) function ad_bind_data(data,n,labels,l,indices,m) bind(c,name='fpp_ad_data')
    character(c_char),intent(in) :: data(*),labels(*),indices(*)
    integer(c_size_t),value :: n,l,m
    integer i,j,k,width,rc
    integer(i64) idx,bytes
    if(.not.allocated(tape).or.allocated(examples))call abort_ad('dataset binding')
    if(l<1.or.l>268435456.or.n<l.or.n>536870911.or.m<4.or.m>536870911)call abort_ad('dataset capacity')
    if(mod(n,l)/=0.or.mod(m,4_c_size_t)/=0)call abort_ad('dataset shape')
    width=int(n/l)
    bytes=n+4*l+m
    call charge(bytes)
    allocate(examples(width,l),classes(l),order(m/4),stat=rc)
    if(rc/=0)call abort_ad('dataset allocation')
    do i=1,int(l)
      k=(i-1)*width
      do j=1,width
        examples(j,i)=transfer(data(k+j),0_c_int8_t)
      end do
      classes(i)=iachar(labels(i))
    end do
    do i=1,int(m/4)
      idx=0
      do j=0,3
        idx=ior(idx,shiftl(int(iachar(indices((i-1)*4+j+1)),i64),8*j))
      end do
      if(idx>=l)call abort_ad('dataset index out of range')
      order(i)=int(idx)+1
    end do
    ad_bind_data=0
  end function

  integer(c_int) function ad_batch(key,target,offset) bind(c,name='fpp_ad_batch')
    integer(i64),value::key,target,offset
    integer a,b,i,j
    if(.not.allocated(examples))call abort_ad('missing dataset')
    a=index_of(key);b=index_of(target)
    associate(x=>tape(a),y=>tape(b))
      if(a==b.or.x%op/=input.or.y%op/=input.or.x%n/=y%n.or.y%m/=1)call abort_ad('minibatch targets')
      if(x%m/=size(examples,1).or.offset<0.or.offset>size(order)-x%n)call abort_ad('minibatch shape or offset')
      do i=1,x%n
        j=order(offset+i)
        x%x(:,i)=real(iand(int(examples(:,j)),255),sp)*(1.0_sp/255.0_sp)
        y%x(1,i)=real(classes(j),sp)
      end do
      x%initialized=.true.;y%initialized=.true.
    end associate
    last_output=0;last_backward=0
    ad_batch=0
  end function

  integer(i64) function ad_hits(key,target) bind(c,name='fpp_ad_hits')
    integer(i64),value :: key,target
    integer a,b,j,k
    a=index_of(key);b=index_of(target)
    ad_hits=0
    associate(x=>tape(a),y=>tape(b))
      if(last_output==0.or..not.x%active.or.y%op/=input.or..not.y%initialized)call abort_ad('evaluate logits first')
      if(x%n/=y%n.or.y%m/=1)call abort_ad('label count')
      if(.not.all(finite(x%x)))call abort_ad('nonfinite logits')
      do j=1,x%n
        k=label(y%x(1,j),x%m)
        if(k==maxloc(x%x(:,j),dim=1))ad_hits=ad_hits+1
      end do
    end associate
  end function

  integer(i64) function ad_argmax(key,row) bind(c,name='fpp_ad_argmax')
    integer(i64),value :: key,row
    integer i
    i=index_of(key)
    associate(x=>tape(i))
      if(last_output==0.or..not.x%active.or.row<0.or.row>=x%n)call abort_ad('prediction index')
      if(.not.all(finite(x%x(:,row+1))))call abort_ad('nonfinite logits')
      ad_argmax=maxloc(x%x(:,row+1),dim=1)-1
    end associate
  end function
