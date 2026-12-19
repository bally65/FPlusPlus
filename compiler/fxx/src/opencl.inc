  ! One ordered FP32 dot per work item. External bindings follow source
  ! declaration order. Keep the output last and require disjoint buffers.
  subroutine emit_opencl(file)
    character(*),intent(in) :: file
    integer i,a,b,bias,product_id,inner,cols,rows
    logical rectify
    character(:),allocatable :: args,expression
    product_id=outid;bias=0
    rectify=v(product_id)%op=='relu'
    if(rectify)product_id=v(product_id)%a
    if(v(product_id)%op=='+')then
      bias=v(product_id)%b
      if(v(bias)%op=='broadcast')bias=v(bias)%a
      product_id=v(product_id)%a
    end if
    if(v(product_id)%op/='matmul')call fail('OpenCL requires a fixed matrix product with optional bias and ReLU',1801)
    a=v(product_id)%a;b=v(product_id)%b
    if(nin/=merge(3,2,bias/=0).or.axes(a)/=2.or.axes(b)/=2.or. &
       v(a)%op/='input'.or.v(b)%op/='input'.or.a==b)call fail('OpenCL requires two distinct matrix inputs',1801)
    do i=1,nin
      if(v(inputs(i))%ty/=0.or.v(inputs(i))%prec/=4)call fail('OpenCL supports binary32 inputs only',1801)
    end do
    rows=v(a)%d(1);inner=v(a)%d(2);cols=v(b)%d(2)
    if(bias/=0)then
      if(v(bias)%op/='input'.or.v(bias)%n/=cols.or.bias==a.or.bias==b) &
        call fail('OpenCL requires a separate column bias',1801)
      if(axes(bias)<1.or.axes(bias)>2)call fail('OpenCL bias must have rank one or two',1801)
      if(v(bias)%d(axes(bias))/=cols)call fail('OpenCL bias must match output width',1801)
    end if
    if(.not.same_shape(v(outid)%d,v(product_id)%d))call fail('OpenCL output shape mismatch',1801)
    args=''
    do i=1,nin
      args=args//'__global const float *restrict v'//str(inputs(i))//', '
    end do
    open(newunit=stream,file=file,status='replace')
    call say('#pragma OPENCL FP_CONTRACT OFF')
    call say('__kernel void fplus('//args//'__global float *restrict output) {')
    call say('  const size_t p = get_global_id(0);')
    call say('  if (p >= '//str(rows*cols)//'u) return;')
    call say('  const size_t row = p / '//str(cols)//'u;')
    call say('  const size_t col = p % '//str(cols)//'u;')
    call say('  float total = 0.0f;')
    call say('  for (size_t k = 0; k < '//str(inner)//'u; ++k) {')
    call say('    total = total + v'//str(a)//'[row*'//str(inner)//'u+k] * v'//str(b)//'[k*'//str(cols)//'u+col];')
    call say('  }')
    expression='total'
    if(bias/=0)expression=expression//' + v'//str(bias)//'[col]'
    if(rectify)expression='fmax(0.0f, '//expression//')'
    call say('  output[p] = '//expression//';')
    call say('}')
    close(stream)
  end subroutine
