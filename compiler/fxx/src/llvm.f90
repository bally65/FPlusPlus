! Direct LLVM back end for fixed-shape maps. Pick lane count from the element kind.
! Vectorize independent operations; each reduction folds lanes in source order.
module llvm
  use tree
  implicit none
  integer :: stream,lanes,precision,span
  integer,allocatable :: extent(:)
  logical :: reducing
  logical,allocatable :: window_only(:)
  character(:),allocatable :: accum
  character(:),allocatable::scalar
contains
  include 'sme.inc'
  include 'nvptx.inc'
  include 'opencl.inc'
  logical function repeats(i)
    integer,intent(in)::i
    integer r,s,j
    repeats=.false.
    s=count(v(i)%d>0);r=count(extent>0)
    if(s==0.or.s>r)return
    do j=1,s
      if(v(i)%d(j)>1)exit
    end do
    repeats=all(v(i)%d(j:s)==extent(r-s+j:r))
  end function
  subroutine configure()
    integer i,a
    reducing=any(v(outid)%op==[character(4)::'sum','mean','dot'])
    extent=v(outid)%d
    if(reducing)extent=v(v(outid)%a)%d
    span=0
    if(allocated(window_only))deallocate(window_only)
    allocate(window_only(nn));window_only=.false.
    do i=1,nn
      if(v(i)%op=='input')window_only(i)=.true.
    end do
    do i=1,nn
      if(.not.v(i)%live)cycle
      a=v(i)%a
      if(a>0.and.v(i)%op/='slice')window_only(a)=.false.
      if(v(i)%b>0)window_only(v(i)%b)=.false.
    end do
    do i=1,nn
      if(.not.v(i)%live.or.v(i)%op/='broadcast')cycle
      a=v(i)%a
      if(reducing.or..not.same_shape(v(i)%d,extent).or..not.repeats(a))then
        span=-1;return
      end if
      if(span/=0.and.span/=v(a)%n)then
        span=-1;return
      end if
      span=v(a)%n
    end do
  end subroutine
  logical function direct_map()
    integer i
    direct_map=.false.
    call configure()
    if(extent(1)==0.or.span<0)return
    ! On M5 the two-input dot is faster through Flang's loop vectorizer.
    ! Keep the fused dot path for composed expressions and explicit --direct.
    if(v(outid)%op=='dot')then
      if(v(v(outid)%a)%op=='input'.and.v(v(outid)%b)%op=='input')return
    end if
    do i=1,nn
      if(.not.v(i)%live)cycle
      if(v(i)%prec/=0.and.v(i)%prec/=v(outid)%prec.and.v(i)%op/='const')return
      select case(v(i)%op)
      case('slice')
        if(v(v(i)%a)%op/='input'.or..not.same_shape(v(i)%d,extent))return
      case('input')
        if(window_only(i))cycle
        if(.not.same_shape(v(i)%d,extent))then
          if(v(i)%n/=span.or..not.repeats(i))return
        end if
      case('sum','mean','dot')
        if(i/=outid)return
      case('const','zeros','ones','+','-','*','/','relu','broadcast')
        continue
      case default
        return
      end select
    end do
    direct_map=.true.
  end function
  function maxop(wide)result(s)
    logical,intent(in)::wide
    character(:),allocatable::s
    s='f'//str(precision*8)
    if(wide)s='v'//str(lanes)//s
    s='@llvm.maxnum.'//s
  end function
  subroutine say(s)
    character(*),intent(in)::s
    write(stream,'(a)')s
  end subroutine
  function sym(i,lane)result(s)
    integer,intent(in)::i,lane
    character(:),allocatable::s
    s='%t'//str(lane)//'_'//str(i)
  end function
  function constant(x,wide)result(s)
    real(real64),intent(in)::x
    logical,intent(in)::wide
    character(:),allocatable::s,b
    character(16)::hex
    if(precision==8)then
      write(hex,'(z16.16)')transfer(x,0_int64)
    else
      write(hex,'(z16.16)')transfer(real(real(x),real64),0_int64)
    end if
    s='0x'//hex
    if(wide)then
      b=scalar//' '//s
      s='<'//repeat(b//', ',lanes-1)//b//'>'
    end if
  end function
  subroutine chunk(lane,offset,column)
    character(*),optional,intent(in)::column
    integer,intent(in)::lane
    character(*),intent(in)::offset
    integer::j,h
    logical::wide
    character(:),allocatable::dt,lhs,op,key,a,b,p,q,zero
    wide=lane==0
    dt=scalar
    if(wide)dt='<'//str(lanes)//' x '//scalar//'>'
    zero='zeroinitializer'
    do j=1,nn
      if(.not.v(j)%live)cycle
      ln=v(j)%origin
      if(v(j)%prec/=0.and.v(j)%prec/=precision.and.v(j)%op/='const') &
        call fail('mixed precision map requires object mode')
      key=sym(j,lane);lhs='  '//key//' = '
      a=sym(v(j)%a,lane);b=sym(v(j)%b,lane)
      op=trim(v(j)%op)
      select case(op)
      case('slice')
        if(v(v(j)%a)%op/='input'.or..not.same_shape(v(j)%d,extent))call fail('IR requires a contiguous input window')
        q=key//'q';p=key//'p'
        call say('  '//q//' = add nuw i64 '//offset//', '//str(int(v(j)%x)))
        call say('  '//p//' = getelementptr '//scalar//', ptr %in'//str(v(j)%a)//', i64 '//q)
        call say(lhs//'load '//dt//', ptr '//p//', align '//str(precision))
      case('input')
        if(window_only(j))cycle
        q=offset
        if(.not.same_shape(v(j)%d,extent))then
          if(.not.present(column).or.v(j)%n/=span.or..not.repeats(j))call fail('IR needs compatible suffix shapes')
          q=column
        end if
        p=key//'p'
        call say('  '//p//' = getelementptr '//scalar//', ptr %in'//str(j)//', i64 '//q)
        call say(lhs//'load '//dt//', ptr '//p//', align '//str(precision))
      case('broadcast')
        call say(lhs//'freeze '//dt//' '//a)
      case('const','zeros','ones')
        if(v(j)%prec==4.and.precision==8.and.op=='const')then
          q=constant(real(real(v(j)%x),real64),wide)
        else
          q=constant(merge(1.0_real64,v(j)%x,op=='ones'),wide)
        end if
        call say(lhs//'freeze '//dt//' '//q)
      case('+','-','*','/')
        select case(op)
        case('+');op='fadd'
        case('-');op='fsub'
        case('*');op='fmul'
        case('/');op='fdiv'
        end select
        call say(lhs//op//' '//dt//' '//a//', '//b)
      case('dot','mean','sum')
        if(j/=outid)call fail('nested reduction requires object mode')
        if(op=='dot')then
          call say(lhs//'fmul '//dt//' '//a//', '//b)
        else
          key=a
        end if
        if(wide)then
          p='%acc'
          do h=0,lanes-1
            q='%lane'//str(h)
            call say('  '//q//' = extractelement '//dt//' '//key//', i32 '//str(h))
            call say('  %add'//str(h)//' = fadd '//scalar//' '//p//', '//q)
            p='%add'//str(h)
          end do
          accum=p
        else
          call say('  %rest'//str(lane)//' = fadd '//dt//' '//accum//', '//key)
          accum='%rest'//str(lane)
        end if
        return
      case('relu')
        call say(lhs//'call '//dt//' '//maxop(wide)//'('//dt//' '//a//', '//dt//' '//zero//')')
      case default
        call fail('direct IR unsupported operation '//op//', use kernel')
      end select
    end do
    p='%out'//str(lane)
    call say('  '//p//' = getelementptr '//scalar//', ptr %dst, i64 '//offset)
    call say('  store '//dt//' '//sym(outid,lane)//', ptr '//p//', align '//str(precision))
  end subroutine
  subroutine row_ir(n)
    integer,intent(in)::n
    character(:),allocatable::offset
    integer j,bulk
    bulk=span-mod(span,lanes)
    call say('  br label %outer')
    call say('outer:')
    call say('  %base = phi i64 [0, %entry], [%nextrow, %advance]')
    if(bulk>0)then
      call say('  br label %columns')
      call say('columns:')
      call say('  %i = phi i64 [0, %outer], [%next, %columns]')
      call say('  %absolute = add nuw i64 %base, %i')
      call chunk(0,'%absolute','%i')
      call say('  %next = add nuw i64 %i, '//str(lanes))
      call say('  %done = icmp eq i64 %next, '//str(bulk))
      call say('  br i1 %done, label %tail, label %columns, !llvm.loop !0')
      call say('tail:')
    end if
    do j=bulk,span-1
      offset='%col'//str(j)
      call say('  '//offset//' = add nuw i64 %base, '//str(j))
      call chunk(j-bulk+1,offset,str(j))
    end do
    call say('  br label %advance')
    call say('advance:')
    call say('  %nextrow = add nuw i64 %base, '//str(span))
    call say('  %finished = icmp eq i64 %nextrow, '//str(n))
    call say('  br i1 %finished, label %exit, label %outer')
    call say('exit:')
    call say('  ret void')
    call say('}')
    if(bulk>0)then
      call say('!0 = distinct !{!0, !1}')
      if(bulk<=8*lanes)then
        call say('!1 = !{!"llvm.loop.unroll.full"}')
      else
        call say('!1 = !{!"llvm.loop.unroll.count", i32 4}')
      end if
    end if
  end subroutine
  subroutine emit_ir(file)
    character(*),intent(in)::file
    character(:),allocatable::s
    integer::j,n,bulk
    call configure()
    if(span<0)call fail('use object mode for general broadcasting')
    if(extent(1)==0)call fail('IR export needs an array or reduction')
    precision=v(outid)%prec
    scalar='float'
    if(precision==8)scalar='double'
    lanes=16/precision
    open(newunit=stream,file=file,status='replace')
    if(any(v(1:nn)%op=='relu'))then
      call say('declare '//scalar//' '//maxop(.false.)//'('//scalar//', '//scalar//')')
      s='<'//str(lanes)//' x '//scalar//'>'
      call say('declare '//s//' '//maxop(.true.)//'('//s//', '//s//')')
    end if
    s='define void @fplus('
    do j=1,nin
      s=s//'ptr noalias readonly %in'//str(inputs(j))//', '
    end do
    call say(s//'ptr noalias writeonly %dst) {')
    call say('entry:')
    n=v(outid)%n
    if(reducing)n=v(v(outid)%a)%n
    if(span>0)then
      call row_ir(n);close(stream);return
    end if
    bulk=n-mod(n,lanes)
    accum='0.000000e+00'
    if(bulk>0)then
      call say('  br label %loop')
      call say('loop:')
      call say('  %i = phi i64 [0, %entry], [%next, %loop]')
      if(reducing)call say('  %acc = phi '//scalar//' [0.000000e+00, %entry], [%add'//str(lanes-1)//', %loop]')
      call chunk(0,'%i')
      call say('  %next = add nuw i64 %i, '//str(lanes))
      call say('  %done = icmp eq i64 %next, '//str(bulk))
      call say('  br i1 %done, label %tail, label %loop, !llvm.loop !0')
      call say('tail:')
    end if
    do j=bulk,n-1
      call chunk(j-bulk+1,str(j))
    end do
    if(reducing)then
      if(v(outid)%op=='mean')then
        call say('  %avg = fdiv '//scalar//' '//accum//', '//constant(real(n,real64),.false.))
        accum='%avg'
      end if
      call say('  store '//scalar//' '//accum//', ptr %dst, align '//str(precision))
    end if
    call say('  ret void')
    call say('}')
    if(bulk>0)then
      call say('!0 = distinct !{!0, !1}')
      call say('!1 = !{!"llvm.loop.unroll.count", i32 4}')
    end if
    close(stream)
  end subroutine
end module
