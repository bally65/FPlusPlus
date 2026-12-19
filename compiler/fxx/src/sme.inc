  ! Explicit SME backend for a two-input FP32 export. Each ZA quadrant
  ! accumulates one 16 x 16 outer product. FMOPA is fused, so this backend
  ! is never selected by the strict default object route.
  subroutine emit_sme(file,operation)
    integer,optional,intent(in)::operation
    character(*),intent(in)::file
    character(*),parameter::pred='<vscale x 4 x i1> splat (i1 true)',vec='<vscale x 4 x float>'
    integer x,y,m,k,n,depth,t,panel_size,pack_right,wide_panel
    logical packed_input,copy_left,strided
    character(:),allocatable::ms,ks,ns,as,bs,work_size,symbol
    character(:),allocatable::lda,ldb,ldc,extra,more,cs16,ks16
    strided=target=='sme_stride'
    if(present(operation))then
      strided=v(operation)%op=='seven'
      x=v(operation)%a;y=v(operation)%b
      packed_input=sme_src(operation)/=x
      symbol='fppsme'//str(operation)
    else
      symbol='fplus'
      if(nin/=2.or.v(outid)%op/='matmul')call fail('SME requires export(a @ b) with two inputs')
      x=v(outid)%a;y=v(outid)%b
      packed_input=v(x)%op=='transpose'.and.axes(x)==2
      if(packed_input)then
        if(v(x)%a/=inputs(1))call fail('SME expects transpose of the first input')
      else
        if(x/=inputs(1))call fail('SME expects the first input on the left')
      end if
      if(y/=inputs(2).or.axes(y)/=2.or.axes(x)<2.or.v(outid)%prec/=4)call fail('SME expects FP32 and one right matrix')
    end if
    k=v(y)%d(1);n=v(y)%d(2);m=v(x)%n/k
    if(strided.and.packed_input)call fail('SME strided leaf needs untransposed inputs')
    if(strided.and.present(operation))then
      if(mod(m,2)+mod(k,2)+mod(n,2)/=0)call fail('internal seven-product alignment')
      k=k/2;n=n/2;m=m/2
    end if
    if(mod(m,32)/=0.or.mod(n,32)/=0.or.mod(k,16)/=0)call fail('SME needs multiples of M=32, K=16, N=32')
    call budget('FPP_SME_PANEL',1024,16,1024,panel_size)
    call budget('FPP_SME_COLUMNS',merge(2048,1024,n<=2048),32,8192,wide_panel)
    if(mod(wide_panel,32)/=0)call fail('FPP_SME_COLUMNS must be a multiple of 32')
    wide_panel=min(wide_panel,n)
    if(mod(panel_size,16)/=0)call fail('FPP_SME_PANEL must be a multiple of 16')
    ms=str(m);ks=str(k);ns=str(n);depth=min(k,panel_size)
    if(strided)then
      lda='%ld_a';ldb='%ld_b';ldc='%ld_c'
      ks16='%ks16';cs16='%cs16'
      extra=',i32 %sa32,i32 %sb32,i32 %sc32,i32 %update'
      more=',i32 %sa32,i32 %sb32,i32 %sc32,i32 %update'
    else
      lda=ks;ldb=ns;ldc=ns
      ks16=str(16*k);cs16=str(16*n)
      extra='';more=''
    end if
    work_size=str(depth*32)
    copy_left=packed_input.and.m>=512.and.n>=256
    call budget('FPP_SME_PACK_B',merge(1,0,n>=1024.and.m>=128),0,1,pack_right)
    open(newunit=stream,file=file,status='replace')
    call say('target triple = "arm64-apple-macosx27.2.0"')
    if(pack_right/=0)then
      call say('declare noalias ptr @malloc(i64)')
      call say('declare void @free(ptr)')
    end if
    call say('declare i32 @llvm.vscale.i32()')
    call say('declare void @llvm.aarch64.sme.zero(i32 immarg)')
    call say('declare void @llvm.aarch64.sme.mopa.nxv4f32(i32 immarg,<vscale x 4 x i1>,<vscale x 4 x i1>,'//vec//','//vec//')')
    call say('declare void @llvm.aarch64.sme.ld1w.horiz.p0(<vscale x 4 x i1>,ptr,i32 immarg,i32)')
    call say('declare void @llvm.aarch64.sme.st1w.horiz.p0(<vscale x 4 x i1>,ptr,i32 immarg,i32)')
    call say('declare void @llvm.aarch64.sme.st1w.vert.p0(<vscale x 4 x i1>,ptr,i32 immarg,i32)')
    ! On the measured Mac, entering and leaving streaming mode dirties FPSR
    ! even for a zero-only tile. Keep the caller's flags across the streaming
    ! call. This opt-in API communicates its result in the output buffer.
    if(strided)then
      call say('define i32 @'//symbol//'(ptr noalias readonly %a,ptr noalias readonly %b,ptr noalias %c'//extra//') {')
      call say('entry:')
      call say('  %bad_a = icmp slt i32 %sa32, '//ks)
      call say('  %bad_b = icmp slt i32 %sb32, '//ns)
      call say('  %bad_c = icmp slt i32 %sc32, '//ns)
      call say('  %bad_flag = icmp ugt i32 %update, 1')
      call say('  %bad1 = or i1 %bad_a, %bad_b')
      call say('  %bad2 = or i1 %bad_c, %bad_flag')
      call say('  %bad = or i1 %bad1, %bad2')
      call say('  br i1 %bad, label %reject, label %launch')
      call say('reject:')
      call say('  ret i32 1')
      call say('launch:')
    else
      call say('define void @'//symbol//'(ptr noalias readonly %a,ptr noalias readonly %b,ptr noalias %c) {')
      call say('entry:')
    end if
    call say('  %prior = call i64 asm sideeffect "mrs $0, FPSR", "=r,~{memory}"()')
    if(pack_right/=0)then
      call say('  %temp = call ptr @malloc(i64 '//str(wide_panel*depth*4)//')')
      call say('  call void @sme_inner(ptr %a,ptr %b,ptr %c,ptr %temp'//more//')')
      call say('  call void @free(ptr %temp)')
    else
      call say('  call void @sme_inner(ptr %a,ptr %b,ptr %c,ptr null'//more//')')
    end if
    call say('  call void asm sideeffect "msr FPSR, $0", "r,~{memory}"(i64 %prior)')
    if(strided)then
      call say('  ret i32 0')
    else
      call say('  ret void')
    end if
    call say('}')
    call say('define internal void @sme_inner(ptr noalias readonly %a,ptr noalias readonly %b,ptr noalias %c,'// &
             'ptr noalias %bp'//extra//') #0 {')
    call say('entry:')
    if(strided)then
      call say('  %ld_a = zext i32 %sa32 to i64')
      call say('  %ld_b = zext i32 %sb32 to i64')
      call say('  %ld_c = zext i32 %sc32 to i64')
      call say('  %ks16 = shl nuw i64 %ld_a, 4')
      call say('  %cs16 = shl nuw i64 %ld_c, 4')
      call say('  %replace = icmp eq i32 %update, 0')
    end if
    if(.not.packed_input.or.copy_left)call say('  %buf = alloca ['//work_size//' x float], align 64')
    call say('  %sv = call i32 @llvm.vscale.i32()')
    if(pack_right/=0)then
      call say('  %vectorok = icmp eq i32 %sv, 4')
      call say('  %scratchok = icmp ne ptr %bp, null')
      call say('  %vlok = and i1 %vectorok, %scratchok')
    else
      call say('  %vlok = icmp eq i32 %sv, 4')
    end if
    ! Keep a shared K-panel of the right operand resident while sweeping
    ! all M rows. Traversing the full right matrix per 32 rows thrashes L2.
    call say('  br i1 %vlok, label %nblock, label %scalar')
    call say('nblock:')
    call say('  %nbegin = phi i64 [0, %entry], [%nnext, %nblock_done]')
    call say('  %nremain = sub nuw i64 '//ns//', %nbegin')
    call say('  %nlast = icmp ule i64 %nremain, '//str(wide_panel))
    call say('  %nwidth = select i1 %nlast, i64 %nremain, i64 '//str(wide_panel))
    call say('  br label %panel')
    call say('panel:')
    call say('  %base = phi i64 [0, %nblock], [%base_next, %panel_done]')
    call say('  %remain = sub nuw i64 '//ks//', %base')
    call say('  %last = icmp ule i64 %remain, '//str(depth))
    call say('  %depth = select i1 %last, i64 %remain, i64 '//str(depth))
    if(strided)then
      call say('  %initial = icmp eq i64 %base, 0')
      call say('  %init = and i1 %initial, %replace')
    else
      call say('  %init = icmp eq i64 %base, 0')
    end if
    call say('  %bo0 = mul nuw i64 %base, '//ldb)
    call say('  %bo = add nuw i64 %bo0, %nbegin')
    if(pack_right/=0)then
      ! Right-panel packing changes each N-stride stream in the hot
      ! reduction into consecutive pairs of ZA vectors. One allocation
      ! covers all panels and is released by the non-streaming caller.
      call say('  br label %bstripe')
      call say('bstripe:')
      call say('  %bc = phi i64 [0,%panel], [%bc_next,%endstripe]')
      call say('  %bo_1 = add nuw i64 %bo, %bc')
      call say('  %b_dest = mul nuw i64 %bc, %depth')
      call say('  br label %bgather')
      call say('bgather:')
      call say('  %bk = phi i64 [0,%bstripe], [%bk_next,%bgather]')
      call say('  %bdelta = mul nuw i64 %bk, '//ldb)
      call say('  %br = add nuw i64 %bo_1, %bdelta')
      call say('  %bpdelta = mul nuw i64 %bk, 32')
      call say('  %bpout = add nuw i64 %b_dest, %bpdelta')
      call say('  %by0 = getelementptr float, ptr %b, i64 %br')
      call say('  %by1 = getelementptr float, ptr %by0, i64 16')
      call say('  %bt0 = getelementptr float, ptr %bp, i64 %bpout')
      call say('  %bt1 = getelementptr float, ptr %bt0, i64 16')
      call say('  %bv0 = load '//vec//', ptr %by0, align 4')
      call say('  %bv1 = load '//vec//', ptr %by1, align 4')
      call say('  store '//vec//' %bv0, ptr %bt0, align 4')
      call say('  store '//vec//' %bv1, ptr %bt1, align 4')
      call say('  %bk_next = add nuw i64 %bk, 1')
      call say('  %bcol_end = icmp eq i64 %bk_next, %depth')
      call say('  br i1 %bcol_end, label %endstripe, label %bgather')
      call say('endstripe:')
      call say('  %bc_next = add nuw i64 %bc, 32')
      call say('  %b_end = icmp eq i64 %bc_next, %nwidth')
      call say('  br i1 %b_end, label %rows, label %bstripe')
      call say('rows:')
      call say('  %row = phi i64 [0, %endstripe], [%row_next, %rows_done]')
    else
      call say('  br label %rows')
      call say('rows:')
      call say('  %row = phi i64 [0, %panel], [%row_next, %rows_done]')
    end if
    call say('  %out_left0 = mul nuw i64 %row, '//ldc)
    call say('  %out_left = add nuw i64 %out_left0, %nbegin')
    if(.not.packed_input)call say('  %a_left = mul nuw i64 %row, '//lda)
    if(.not.packed_input)then
      call say('  %ao = add nuw i64 %base, %a_left')
      call say('  br label %transpose')
      call say('transpose:')
      call say('  %col = phi i64 [0, %rows], [%col_next, %packed]')
      call say('  %astart = add nuw i64 %ao, %col')
      call say('  %bufstart = mul nuw i64 %col, 32')
      call say('  br label %fill')
      call say('fill:')
      call say('  %fr = phi i64 [0, %transpose], [%fr_next, %fill]')
      call say('  %fi = trunc i64 %fr to i32')
      call say('  %fstep = mul nuw i64 %fr, '//lda)
      call say('  %fo = add nuw i64 %astart, %fstep')
      call say('  %fx = getelementptr float, ptr %a, i64 %fo')
      call say('  %fy = getelementptr float, ptr %fx, i64 '//ks16)
      call transfer_tile('ld1w.horiz',0,'%fx','%fi')
      call transfer_tile('ld1w.horiz',1,'%fy','%fi')
      call say('  %fr_next = add nuw i64 %fr, 1')
      call say('  %filled = icmp eq i64 %fr_next, 16')
      call say('  br i1 %filled, label %pack, label %fill')
      call say('pack:')
      call say('  %pc = phi i64 [0, %fill], [%pc_next, %pack]')
      call say('  %pi = trunc i64 %pc to i32')
      call say('  %step = mul nuw i64 %pc, 32')
      call say('  %po = add nuw i64 %bufstart, %step')
      call say('  %px = getelementptr float, ptr %buf, i64 %po')
      call say('  %py = getelementptr float, ptr %px, i64 16')
      call transfer_tile('st1w.vert',0,'%px','%pi')
      call transfer_tile('st1w.vert',1,'%py','%pi')
      call say('  %pc_next = add nuw i64 %pc, 1')
      call say('  %packed_all = icmp eq i64 %pc_next, 16')
      call say('  br i1 %packed_all, label %packed, label %pack')
      call say('packed:')
      call say('  %col_next = add nuw i64 %col, 16')
      call say('  %pack_done = icmp eq i64 %col_next, %depth')
      call say('  br i1 %pack_done, label %columns, label %transpose')
      call say('columns:')
      call say('  %j = phi i64 [0, %packed], [%j_next, %tile_done]')
    else
      call say('  %apanel = mul nuw i64 %base, '//ms)
      call say('  %ao = add nuw i64 %apanel, %row')
      if(copy_left)then
        call say('  br label %copy_x')
        call say('copy_x:')
        call say('  %cx = phi i64 [0,%rows],[%cx_next,%copy_x]')
        call say('  %cs = mul nuw i64 %cx, '//ms)
        call say('  %cs0 = add nuw i64 %cs,%ao')
        call say('  %cx0 = getelementptr float, ptr %a, i64 %cs0')
        call say('  %cx1 = getelementptr float, ptr %cx0, i64 16')
        call say('  %cw = mul nuw i64 %cx, 32')
        call say('  %cw0 = getelementptr float, ptr %buf, i64 %cw')
        call say('  %cw1 = getelementptr float, ptr %cw0, i64 16')
        call say('  %cv0 = load '//vec//',ptr %cx0,align 4')
        call say('  %cv1 = load '//vec//',ptr %cx1,align 4')
        call say('  store '//vec//' %cv0,ptr %cw0,align 4')
        call say('  store '//vec//' %cv1,ptr %cw1,align 4')
        call say('  %cx_next = add nuw i64 %cx,1')
        call say('  %copied = icmp eq i64 %cx_next,%depth')
        call say('  br i1 %copied, label %columns, label %copy_x')
        call say('columns:')
        call say('  %j = phi i64 [0, %copy_x], [%j_next, %tile_done]')
      else
        call say('  br label %columns')
        call say('columns:')
        call say('  %j = phi i64 [0, %rows], [%j_next, %tile_done]')
      end if
    end if
    call say('  %co = add nuw i64 %out_left, %j')
    if(pack_right/=0)then
      call say('  %bstart = mul nuw i64 %j, %depth')
    else
      call say('  %bstart = add nuw i64 %bo, %j')
    end if
    call say('  br i1 %init, label %zero, label %reload')
    call say('zero:')
    call say('  call void @llvm.aarch64.sme.zero(i32 255)')
    call say('  br label %reduction')
    call say('reload:')
    call say('  %rs = phi i64 [0, %columns], [%rs_next, %reload]')
    call output_rows('rs','ld1w.horiz')
    call say('  %rs_next = add nuw i64 %rs, 1')
    call say('  %loaded = icmp eq i64 %rs_next, 16')
    call say('  br i1 %loaded, label %reduction, label %reload')
    call say('reduction:')
    call say('  %l = phi i64 [0, %zero], [0, %reload], [%l_next, %reduction]')
    if(packed_input.and..not.copy_left)then
      call say('  %ls = mul nuw i64 %l, '//ms)
      call say('  %la = add nuw i64 %ao, %ls')
      call say('  %a0 = getelementptr float, ptr %a, i64 %la')
    else
      call say('  %la = mul nuw i64 %l, 32')
      call say('  %a0 = getelementptr float, ptr %buf, i64 %la')
    end if
    if(pack_right/=0)then
      call say('  %lbs = mul nuw i64 %l, 32')
      call say('  %lb = add nuw i64 %bstart, %lbs')
      call say('  %b0 = getelementptr float, ptr %bp, i64 %lb')
    else
      call say('  %lbs = mul nuw i64 %l, '//ldb)
      call say('  %lb = add nuw i64 %bstart, %lbs')
      call say('  %b0 = getelementptr float, ptr %b, i64 %lb')
    end if
    call say('  %a1 = getelementptr float, ptr %a0, i64 16')
    call say('  %b1 = getelementptr float, ptr %b0, i64 16')
    do t=0,1
      call say('  %u'//str(t)//' = load '//vec//', ptr %a'//str(t)//', align 4')
      call say('  %v'//str(t)//' = load '//vec//', ptr %b'//str(t)//', align 4')
    end do
    do t=0,3
      as=vec//' %u'//str(t/2);bs=vec//' %v'//str(mod(t,2))
      call say('  call void @llvm.aarch64.sme.mopa.nxv4f32(i32 '//str(t)//','//pred//','//pred//','//as//','//bs//')')
    end do
    call say('  %l_next = add nuw i64 %l, 1')
    call say('  %reduced = icmp eq i64 %l_next, %depth')
    call say('  br i1 %reduced, label %store, label %reduction, !llvm.loop !0')
    call say('store:')
    call say('  %ws = phi i64 [0,%reduction], [%ws_next,%store]')
    call output_rows('ws','st1w.horiz')
    call say('  %ws_next = add nuw i64 %ws, 1')
    call say('  %stored = icmp eq i64 %ws_next, 16')
    call say('  br i1 %stored, label %tile_done, label %store')
    call say('tile_done:')
    call say('  %j_next = add nuw i64 %j, 32')
    call say('  %j_done = icmp eq i64 %j_next, %nwidth')
    call say('  br i1 %j_done, label %rows_done, label %columns')
    call say('rows_done:')
    call say('  %row_next = add nuw i64 %row, 32')
    call say('  %rows_finished = icmp eq i64 %row_next, '//ms)
    call say('  br i1 %rows_finished, label %panel_done, label %rows')
    call say('panel_done:')
    call say('  %base_next = add nuw i64 %base, %depth')
    call say('  br i1 %last, label %nblock_done, label %panel')
    call say('nblock_done:')
    call say('  %nnext = add nuw i64 %nbegin, %nwidth')
    call say('  br i1 %nlast, label %return, label %nblock')
    ! A different streaming vector length must never be used with fixed 16-lane panels.
    call say('scalar:')
    call say('  %cell = phi i64 [0,%entry], [%cell_next,%swrite]')
    call say('  %sr = udiv i64 %cell, '//ns)
    call say('  %sc = urem i64 %cell, '//ns)
    call say('  %srk = mul nuw i64 %sr, '//lda)
    if(strided)then
      call say('  %src = mul nuw i64 %sr, %ld_c')
      call say('  %addr = add nuw i64 %src, %sc')
      call say('  %cp = getelementptr float, ptr %c, i64 %addr')
      call say('  br i1 %replace, label %sloop, label %addc')
      call say('addc:')
      call say('  %before = load float, ptr %cp, align 4')
      call say('  br label %sloop')
      call say('sloop:')
      call say('  %sk = phi i64 [0,%scalar],[0,%addc],[%sk_next,%sloop]')
      call say('  %sum = phi float [0.0,%scalar],[%before,%addc],[%total,%sloop]')
    else
      call say('  br label %sloop')
      call say('sloop:')
      call say('  %sk = phi i64 [0,%scalar], [%sk_next,%sloop]')
      call say('  %sum = phi float [0.0,%scalar], [%total,%sloop]')
    end if
    if(packed_input)then
      call say('  %sta = mul nuw i64 %sk, '//ms)
      call say('  %sa = add nuw i64 %sr, %sta')
    else
      call say('  %sa = add nuw i64 %srk, %sk')
    end if
    call say('  %stb = mul nuw i64 %sk, '//ldb)
    call say('  %sb = add nuw i64 %sc, %stb')
    call say('  %sap = getelementptr float, ptr %a, i64 %sa')
    call say('  %sbp = getelementptr float, ptr %b, i64 %sb')
    call say('  %av = load float, ptr %sap, align 4')
    call say('  %bv = load float, ptr %sbp, align 4')
    call say('  %prod = fmul float %av, %bv')
    call say('  %total = fadd float %sum, %prod')
    call say('  %sk_next = add nuw i64 %sk, 1')
    call say('  %sdone = icmp eq i64 %sk_next, '//ks)
    call say('  br i1 %sdone, label %swrite, label %sloop')
    call say('swrite:')
    if(.not.strided)call say('  %cp = getelementptr float, ptr %c, i64 %cell')
    call say('  store float %total, ptr %cp, align 4')
    call say('  %cell_next = add nuw i64 %cell, 1')
    call say('  %all = icmp eq i64 %cell_next, '//str(m*n))
    call say('  br i1 %all, label %return, label %scalar')
    call say('return:')
    call say('  ret void')
    call say('}')
    call say('attributes #0 = { noinline nounwind "aarch64_new_za" "aarch64_pstate_sm_body" "target-features"="+sme" }')
    call say('!0 = distinct !{!0, !1}')
    call say('!1 = !{!"llvm.loop.unroll.count", i32 4}')
    close(stream)
  contains
    subroutine transfer_tile(op,tile,ptr,lane)
      character(*),intent(in)::op,ptr,lane
      integer,intent(in)::tile
      call say('  call void @llvm.aarch64.sme.'//op//'.p0('//pred//',ptr '//ptr//', i32 '//str(tile)//',i32 '//lane//')')
    end subroutine
    subroutine output_rows(id,op)
      character(*),intent(in)::id,op
      integer j
      character(:),allocatable::p
      p='%'//id
      call say('  '//p//'i = trunc i64 '//p//' to i32')
      call say('  '//p//'stride = mul nuw i64 '//p//', '//ldc)
      call say('  '//p//'off = add nuw i64 %co, '//p//'stride')
      call say('  '//p//'0 = getelementptr float, ptr %c, i64 '//p//'off')
      call say('  '//p//'1 = getelementptr float, ptr '//p//'0, i64 16')
      call say('  '//p//'2 = getelementptr float, ptr '//p//'0, i64 '//cs16)
      call say('  '//p//'3 = getelementptr float, ptr '//p//'2, i64 16')
      do j=0,3
        call transfer_tile(op,j,p//str(j),p//'i')
      end do
    end subroutine
  end subroutine

  subroutine plan_sme(device)
    character(*),intent(in)::device
    integer i,j,a,b,m,k,n,counted
    logical trans
    allocate(sme_src(nn),sme_code(nn));sme_src=0;sme_code=0;counted=0
    do i=1,nn
      if(.not.v(i)%live.or.v(i)%prec/=4.or.is_dynamic(i))cycle
      if(v(i)%op/='matmul'.and.v(i)%op/='seven')cycle
      a=v(i)%a;b=v(i)%b
      if(axes(a)<2.or.axes(b)/=2)cycle
      k=v(b)%d(1);m=v(a)%n/k;n=v(b)%d(2)
      if(mod(m,32)/=0.or.mod(n,32)/=0.or.mod(k,16)/=0)cycle
      if(v(i)%op=='seven')then
        if(mod(m,64)/=0.or.mod(k,32)/=0.or.mod(n,64)/=0)cycle
      end if
      trans=v(a)%op=='transpose'.and.axes(a)==2.and.v(a)%refs==1.and.v(i)%op/='seven'
      sme_src(i)=a
      if(trans)then
        sme_src(i)=v(a)%a
        v(a)%material=.false.
      end if
      ! Share machine code across repeated multiplications with the same plan.
      do j=1,i-1
        if(sme_code(j)/=j.or.v(i)%op/=v(j)%op)cycle
        if((sme_src(j)/=v(j)%a).neqv.trans)cycle
        if(v(v(j)%a)%n/=v(a)%n)cycle
        if(.not.same_shape(v(v(j)%b)%d,v(b)%d))cycle
        sme_code(i)=j;exit
      end do
      if(sme_code(i)>0)cycle
      sme_code(i)=i;counted=counted+1
      call emit_sme(device//'.'//str(i)//'.ll',i)
    end do
    if(counted==0)call fail('SME needs a live static FP32 matrix product with multiples of M=32, K=16, N=32')
    write(error_unit,'(a)')'F++ SME: '//str(count(sme_code>0))//' products, '//str(counted)//' kernels, fused FP32'
  end subroutine
