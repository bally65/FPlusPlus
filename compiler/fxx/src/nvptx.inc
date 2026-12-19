  ! One thread per output. Compute the flattened index in 64 bits before
  ! narrowing anything. The guarded exit covers non-multiple launch sizes.
  subroutine emit_nvvm(file)
    character(*),intent(in)::file
    character(:),allocatable :: proto,arg
    integer i,j,a,b,product_id,bias_id
    logical mat,rectified
    ! Match only the declared affine post-operation. Unsupported broadcasts
    ! fall back to the existing diagnostic before any device file is opened.
    product_id=outid
    rectified=v(outid)%op=='relu'
    if(rectified)product_id=v(product_id)%a
    bias_id=0
    if(v(product_id)%op=='+')then
      if(v(v(product_id)%a)%op=='matmul')then
        bias_id=v(product_id)%b
        if(v(bias_id)%op=='broadcast')bias_id=v(bias_id)%a
        product_id=v(product_id)%a
      end if
    end if
    mat=v(product_id)%op=='matmul'
    if(mat)then
      a=v(product_id)%a;b=v(product_id)%b
      if(nin/=merge(3,2,bias_id/=0).or.v(a)%op/='input'.or.v(b)%op/='input'.or.axes(a)/=2.or.axes(b)/=2) &
        call fail('PTX matrix multiply needs two rank-2 inputs and an optional column bias',1501)
      if(v(a)%prec/=v(b)%prec)call fail('PTX matrix multiply needs equal precision',1501)
      if(bias_id/=0)then
        if(v(bias_id)%op/='input'.or.v(bias_id)%prec/=v(a)%prec.or. &
           v(bias_id)%n/=v(b)%d(2).or.axes(bias_id)<1.or.axes(bias_id)>2) &
          call fail('PTX affine bias must be a separate input of the output width and precision',1501)
        if(v(bias_id)%d(axes(bias_id))/=v(b)%d(2).or..not.same_shape(v(outid)%d,v(product_id)%d)) &
          call fail('PTX affine bias needs one value per output column',1501)
      end if
    else
      call configure()
      if(reducing.or..not.direct_map())call fail('PTX supports fixed pointwise maps and affine matrix products',1501)
    end if
    precision=v(outid)%prec
    scalar='float'
    if(precision==8)scalar='double'
    lanes=16/precision
    open(newunit=stream,file=file,status='replace')
    call say('target triple = "nvptx64-nvidia-cuda"')
    call say('declare i32 @llvm.nvvm.read.ptx.sreg.tid.x() nounwind memory(none)')
    call say('declare i32 @llvm.nvvm.read.ptx.sreg.ctaid.x() nounwind memory(none)')
    call say('declare i32 @llvm.nvvm.read.ptx.sreg.ntid.x() nounwind memory(none)')
    if(any(v(:nn)%op=='relu'))call say('declare '//scalar//' '//maxop(.false.)//'('//scalar//', '//scalar//')')
    proto='define ptx_kernel void @fplus('
    do j=1,nin
      proto=proto//'ptr addrspace(1) noalias readonly %arg'//str(j)//', '
    end do
    call say(proto//'ptr addrspace(1) noalias writeonly %output) {')
    call say('entry:')
    call say('  %lane = call i32 @llvm.nvvm.read.ptx.sreg.tid.x()')
    call say('  %block = call i32 @llvm.nvvm.read.ptx.sreg.ctaid.x()')
    call say('  %size = call i32 @llvm.nvvm.read.ptx.sreg.ntid.x()')
    call say('  %tid = zext i32 %lane to i64')
    call say('  %bid = zext i32 %block to i64')
    call say('  %width = zext i32 %size to i64')
    call say('  %first = mul nuw i64 %bid, %width')
    call say('  %i = add nuw i64 %first, %tid')
    call say('  %valid = icmp ult i64 %i, '//str(v(outid)%n))
    call say('  br i1 %valid, label %work, label %exit')
    call say('work:')
    do j=1,nin
      i=inputs(j)
      arg='%arg'//str(j)
      call say('  %in'//str(i)//' = addrspacecast ptr addrspace(1) '//arg//' to ptr')
    end do
    call say('  %dst = addrspacecast ptr addrspace(1) %output to ptr')
    if(mat)then
      call cuda_product(a,b,bias_id,rectified)
    else if(span>0)then
      call say('  %col = urem i64 %i, '//str(span))
      call chunk(1,'%i','%col')
    else
      call chunk(1,'%i')
    end if
    call say('  br label %exit')
    call say('exit:')
    call say('  ret void')
    call say('}')
    close(stream)
  end subroutine

  subroutine cuda_product(a,b,bias_id,rectified)
    integer,intent(in)::a,b,bias_id
    logical,intent(in)::rectified
    character(:),allocatable :: n,k,alignment,result_name
    n=str(v(b)%d(2));k=str(v(a)%d(2));alignment=', align '//str(precision)
    call say('  %row = udiv i64 %i, '//n)
    call say('  %col = urem i64 %i, '//n)
    call say('  %rowbase = mul nuw i64 %row, '//k)
    call say('  br label %inner')
    call say('inner:')
    call say('  %depth = phi i64 [0, %work], [%next, %inner]')
    call say('  %sum = phi '//scalar//' [0.0, %work], [%total, %inner]')
    call say('  %ia = add nuw i64 %rowbase, %depth')
    call say('  %offset = mul nuw i64 %depth, '//n)
    call say('  %ib = add nuw i64 %offset, %col')
    call say('  %pa = getelementptr '//scalar//', ptr %in'//str(a)//', i64 %ia')
    call say('  %pb = getelementptr '//scalar//', ptr %in'//str(b)//', i64 %ib')
    call say('  %a = load '//scalar//', ptr %pa'//alignment)
    call say('  %b = load '//scalar//', ptr %pb'//alignment)
    call say('  %product = fmul '//scalar//' %a, %b')
    call say('  %total = fadd '//scalar//' %sum, %product')
    call say('  %next = add nuw i64 %depth, 1')
    call say('  %done = icmp eq i64 %next, '//k)
    call say('  br i1 %done, label %writeback, label %inner')
    call say('writeback:')
    result_name='%total'
    if(bias_id/=0)then
      call say('  %bias_ptr = getelementptr '//scalar//', ptr %in'//str(bias_id)//', i64 %col')
      call say('  %bias = load '//scalar//', ptr %bias_ptr'//alignment)
      call say('  %shifted = fadd '//scalar//' %total, %bias')
      result_name='%shifted'
    end if
    if(rectified)then
      call say('  %active = call '//scalar//' '//maxop(.false.)//'('//scalar//' '//result_name//', '//scalar//' 0.0)')
      result_name='%active'
    end if
    call say('  %p = getelementptr '//scalar//', ptr %dst, i64 %i')
    call say('  store '//scalar//' '//result_name//', ptr %p'//alignment)
  end subroutine
