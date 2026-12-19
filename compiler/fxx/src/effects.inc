  function fstring(raw)result(s)
    character(*),intent(in)::raw
    character(:),allocatable::s
    integer h
    s="'"
    do h=1,len(raw)
      if(raw(h:h)=="'")s=s//"'"
      s=s//raw(h:h)
    end do
    s=s//"'"
  end function

  function ref(k)result(s)
    integer,intent(in)::k
    character(:),allocatable::s
    if(v(k)%op=='const')then
      s=val(k)
    else
      s=name(k)
    end if
  end function

  subroutine print_number(id,expression,more)
    integer,intent(in) :: id
    character(*),intent(in) :: expression
    logical,intent(in) :: more
    character(:),allocatable :: edit,tail
    if(.not.stable_output)then
      if(more)then
        call put("write(*,'(1x,g0,1x)',advance='no') "//expression)
      else
        call put("print *, "//expression)
      end if
      return
    end if
    ! Explicit decimal point, nearest rounding and exponent width. 9 and
    ! 17 significant digits allow exact finite binary32/64 round trips.
    if(v(id)%ty>0.or.(v(id)%op=='const'.and.v(id)%prec==0))then
      edit='i0'
    else if(v(id)%prec==8)then
      edit='es24.16e3'
    else
      edit='es16.8e3'
    end if
    tail=''
    if(more)then
      edit=edit//',1x'
      tail=",advance='no'"
    end if
    call put("write(*,'(dp,rn,ss,*(1x,"//edit//"))'"//tail//") "//expression)
  end subroutine

  function filepath(i)result(s)
    integer,intent(in)::i
    character(:),allocatable::s
    if(aux(i)>0)then
      s='trim(path_arg('//str(aux(i))//'))'
    else
      if(v(i)%op=='save')then
        s=ref(v(i)%b)
      else
        s=ref(v(i)%a)
      end if
    end if
  end function

  logical function effect(i)result(yes)
    integer,intent(in)::i
    integer a,b,h
    character(:),allocatable::z,s,tail
    yes=.true.
    a=v(i)%a;b=v(i)%b;z=name(i)
    select case(v(i)%op)
    case('sourcepoint')
      call observer_hit(i)
    case('label')
      tail=''
      if(aux(i)>0)tail=",advance='no'"
      s=text_of(i)%text
      if(aux(i)>0)s=s//' '
      call put("write(*,'(a)'"//tail//") "//fstring(s))
    case('display')
      if(is_dynamic(a))then
        if(axes(a)==0)then
          s='1'
        else
          s='max(1,'//name(a)//'%dims('//str(axes(a))//'))'
        end if
        call put('do i=0,size('//buffer_name(a)//')-1,'//s)
        call print_number(a,buffer_name(a)//'(i:i+'//s//'-1)',aux(i)>0)
        call put('end do')
        return
      end if
      h=count(v(a)%d>0)
      if(is_text(a))then
        if(aux(i)>0)then
          call put("write(*,'(a)',advance='no') "//ref(a)//"//' '")
        else
          call put("write(*,'(a)') "//ref(a))
        end if
      else if(aux(i)>0)then
        call print_number(a,ref(a),.true.)
      else if(h>=2)then
        call put('do i=0,'//str(v(a)%n-1)//','//str(v(a)%d(h)))
        call print_number(a,name(a)//'(i:i+'//str(v(a)%d(h)-1)//')',.false.)
        call put('end do')
      else
        call print_number(a,ref(a),.false.)
      end if
    case('assertion')
      s='('//ref(a)//'==0)'
      if(v(a)%d(1)>0)s='any('//s//')'
      if(is_dynamic(a))s='any('//buffer_name(a)//'==0)'
      call put('if('//s//')call fpp_error("assertion failed",'//location(i)//')')
    case('branch')
      call put('if('//ref(a)//'/=0)then')
    case('otherwise')
      call put('else')
    case('endbranch')
      call put('end if')
    case('body')
      call put('body'//local_number(aux(i))//': block')
    case('endbody')
      call put('end block body'//local_number(aux(i)))
    case('setret')
      if(destination(a)/=b)call write_value(b,a)
      if(aux(i)==0)then
        call finish_native(i)
      else
        call put('exit body'//local_number(aux(i)))
      end if
    case('loopstart')
      call put('loop'//local_number(i)//': do')
    case('rangestart')
      call put('block')
      if(unit_range(i))then
        call put('integer(8) :: ri'//local_number(i))
        call put('loop'//local_number(i)//': do ri'//local_number(i)//'=0_8,max(0_8,'//ref(b)//')-1_8')
        return
      end if
      if(v(i)%ty==8)then
        ! The exclusive stop and the final increment can both lie outside
        ! signed 64 bits. Narrow only the actual values seen by the body.
        call put('integer(16) :: ri'//local_number(i)//',fstart,fstop,fstep')
        call put('fstart=int('//ref(a)//',16)')
        call put('fstop=int('//ref(b)//',16)')
        call put('fstep=int('//ref(aux(i))//',16)')
        ! Some native DO lowerings narrow the trip count to signed i64,
        ! even with an i128 induction variable. A valid half-open i64 range
        ! can contain 2**64-1 values. Advance in i128 before each test so
        ! CYCLE cannot skip the increment. Both sentinels fit this carrier.
        call put('if(fstep==0)call fpp_error("zero step in range",'//location(i)//')')
        s='ri'//local_number(i)
        call put(s//'=fstart-fstep')
        call put('loop'//local_number(i)//': do')
        call put(s//'='//s//'+fstep')
        call put('if((fstep>0.and.'//s//'>=fstop).or.(fstep<0.and.'//s//'<=fstop))exit loop'//local_number(i))
        return
      else
        call put('integer(8) :: ri'//local_number(i)//',fstart,fstop,fstep')
        call put('fstart=range_value(real('//ref(a)//',8),'//location(i)//')')
        call put('fstop=range_value(real('//ref(b)//',8),'//location(i)//')')
        call put('fstep=range_value(real('//ref(aux(i))//',8),'//location(i)//')')
        s='1_8'
      end if
      call put('if(fstep==0)call fpp_error("zero step in range",'//location(i)//')')
      call put('loop'//local_number(i)//': do ri'//local_number(i)//'=fstart,fstop-sign('//s//',fstep),fstep')
    case('cleanup')
      call run_cleanup(a)
    case('continue')
      if(m1_profile)call unwind_until(i,aux(i)+1)
      call put('cycle loop'//local_number(aux(i)))
    case('break')
      if(m1_profile)call unwind_until(i,aux(i)+1)
      call put('exit loop'//local_number(aux(i)))
    case('loopguard')
      call put('if('//ref(a)//'==0)exit')
    case('update')
      if(is_dynamic(b))then
        call put('call tensor_swap('//name(b)//','//name(a)//')')
      else
        call write_value(b,a)
      end if
    case('loopend')
      call put('end do loop'//local_number(aux(i)))
      if(v(aux(i))%op=='rangestart')call put('end block')
    case('save')
      if(b/=0)call put('call check_path('//filepath(i)//','//location(i)//')')
      if(is_dynamic(a))then
        s='1'
        if(axes(a)==2)s=name(a)//'%dims(2)'
        if(array_preview)call put('if(size('//buffer_name(a)//')==0)call fpp_error("empty CSV output",'//location(i)//')')
        call put('call write_table('//filepath(i)//',real('//buffer_name(a)//',8),'//s//')')
        return
      end if
      h=merge(v(a)%d(2),1,v(a)%d(2)>0)
      call put('call write_table('//filepath(i)//',real('//name(a)//',8),'//str(h)//')')
    case default
      yes=.false.
    end select
  end function

  subroutine io_helpers()
    logical uses_int,uses_text,needs_errors
    needs_errors=any(v(:nn)%op=='assertion'.or.v(:nn)%op=='rangestart'.or.v(:nn)%op=='index'.or. &
      v(:nn)%op=='monotime'.or.v(:nn)%op=='csv')
    uses_text=any(v(:nn)%ty<0)
    uses_int=any(v(:nn)%ty>0).or.uses_text
    if(.not.needs_errors.and..not.split_trig.and..not.session.and.nproc==0.and..not.uses_int.and..not.any(use_seven).and. &
        .not.any(v(:nn)%op=='arg'.or.v(:nn)%op=='csv'.or.v(:nn)%op=='save'.or.v(:nn)%op=='rangestart'))return
    call put('contains')
    if(uses_ffi)call ffi_helpers()
    if(any(v(:nn)%op=='native_bytes'))call runtime_part('c_bytes.inc')
    if(split_trig)call runtime_part('trig.inc')
    if(watchpoints)call runtime_part('watch.inc')
    if(profiling)call runtime_part('profile.inc')
    if(uses_int.or.nproc>0.or.watchpoints.or.needs_errors)then
      call traceback_body()
      call runtime_part('errors.inc')
    end if
    if(uses_int)then
      call runtime_part('integers.inc')
      if(any(v(:nn)%ty>16))call runtime_part('unsigned.inc')
    end if
    if(session)then
      call runtime_part('session.inc')
      if(any(v(:nn)%ty<=-11))call runtime_part('session_store.inc')
    end if
    if(uses_text)call runtime_part('strings.inc')
    if(any(v(:nn)%op=='format_shortest'.or.v(:nn)%op=='format_general'))call runtime_part('shortest.inc')
    if(any(v(:nn)%op=='byte_chr'.or.v(:nn)%op=='base64_encode'.or.v(:nn)%op=='format_fixed')) &
      call runtime_part('encoding.inc')
    if(any((v(:nn)%op=='fp_probe'.or.v(:nn)%op=='fma').and.v(:nn)%prec==4))call runtime_part('ieee_ops.inc',real_kind=4)
    if(any((v(:nn)%op=='fp_probe'.or.v(:nn)%op=='fma').and.v(:nn)%prec==8))call runtime_part('ieee_ops.inc',real_kind=8)
    if(uses_tensor)call runtime_part('tensor.inc')
    if(any(v(:nn)%op=='tensor_axis'))call runtime_part('axis.inc')
    if(any(v(:nn)%op=='tensor_pack'.or.v(:nn)%op=='tensor_unpack'.or.v(:nn)%op=='tensor_qlinear')) &
        call runtime_part('packed.inc')
    if(any(v(:nn)%op=='tensor_walsh'.or.v(:nn)%op=='tensor_xor'))call runtime_part('walsh.inc')
    if(any(v(:nn)%op=='tensor_fft'))call runtime_part('fft.inc')
    if(any(v(:nn)%op=='tensor_band'))then
      call runtime_part('band_kernel.inc')
      call runtime_part('band_product.inc')
    end if
    if(any(v(:nn)%op=='tensor_csr'))call runtime_part('sparse.inc')
    if(any(v(:nn)%ty<=-11))call runtime_part('containers.inc')
    if(allocated(last_read))call runtime_part('i32_gemm.inc')
    if(any(v(:nn)%op=='fields'.or.v(:nn)%op=='join_fields'.or.v(:nn)%op=='count_fields')) &
      call runtime_part('fields.inc')
    if(any(v(:nn)%op=='rangestart'))then
      call put('integer(8) function range_value(x,line)')
      call put('integer, intent(in) :: line')
      call put('real(8), intent(in) :: x')
      call put('if(ibits(transfer(x,0_8),52,11)==2047)call fpp_error("nonfinite range bound",line)')
      call put('if(abs(x)>9007199254740991.0_8.or.x/=aint(x))call fpp_error("range requires exact integers",line)')
      call put('range_value=int(x,8)')
      call put('end function')
    end if
    call put('function path_arg(pos)result(s)')
    call put('integer,intent(in)::pos')
    call put('integer e')
    call put('character(4096)s')
    call put('call get_command_argument(pos,s,status=e)')
    call put('if(e/=0.or.len_trim(s)==0)error stop "missing or invalid argument"')
    call put('end function')
    call put('function numeric(token)result(x)')
    call put('character(*),intent(in)::token')
    call put('integer e,j')
    call put('real(8) x')
    call put('character(:),allocatable::s')
    call put('s=trim(adjustl(token))')
    call put('if(len(s)==0.or.verify(s,"0123456789.+-eE")/=0)error stop "expected a decimal number"')
    call put('do j=2,len(s)')
    call put('if(index("+-",s(j:j))>0.and.index("eE",s(j-1:j-1))==0)error stop "invalid decimal number"')
    call put('end do')
    call put('read(s,*,iostat=e)x')
    call put('if(e/=0)error stop "invalid number"')
    call put('if(ibits(transfer(x,0_8),52,11)==2047)error stop "nonfinite number"')
    call put('end function')
    if(any(v(:nn)%op=='tensor_csv'))call runtime_part('csv_dims.inc')
    if(any(v(:nn)%op=='csv'.or.v(:nn)%op=='tensor_csv'))then
      call put('subroutine read_table(path,data,cols)')
      call put('use iso_fortran_env,only:iostat_end,iostat_eor')
      call put('character(*),intent(in)::path')
      call put('real(8),intent(out)::data(0:)')
      call put('integer,intent(in)::cols')
      call put('character(65536) row')
      call put('integer a,j,fd,e,q,b,lenrow')
      call put('open(newunit=fd,file=path,status="old",action="read",iostat=e)')
      call put('if(e/=0)error stop "cannot open input CSV"')
      call put('do j=0,size(data)-1,cols')
      call put('read(fd,"(a)",advance="no",iostat=e,size=lenrow)row')
      call put('if(e/=iostat_eor)error stop "missing CSV row or row exceeds 65535 bytes"')
      call put('if(lenrow>0)then')
      call put('if(row(lenrow:lenrow)==achar(13))lenrow=lenrow-1')
      call put('end if')
      call put('a=1')
      call put('do q=0,cols-1')
      call put('b=index(row(a:lenrow),",")')
      call put('if((q==cols-1).neqv.(b==0))error stop "wrong number of CSV columns"')
      call put('if(b==0)b=lenrow-a+2')
      call put('data(j+q)=numeric(row(a:a+b-2))')
      call put('a=a+b')
      call put('end do')
      call put('end do')
      call put('do')
      call put('read(fd,"(a)",advance="no",iostat=e,size=lenrow)row')
      call put('if(e==iostat_end)exit')
      call put('if(e/=iostat_eor.or.lenrow>0)error stop "extra CSV rows"')
      call put('end do')
      call put('close(fd)')
      call put('end subroutine')
    end if
    if(any(v(:nn)%op=='save'))then
      call put('subroutine write_table(path,data,cols)')
      call put('character(*),intent(in)::path')
      call put('real(8),intent(in)::data(0:)')
      call put('integer,intent(in)::cols')
      call put('integer j,fd,e')
      call put('if(cols>2520)error stop "output CSV row too wide"')
      call put('if(any(ibits(transfer(data,0_8,size(data)),52,11)==2047))error stop "nonfinite CSV value"')
      call put('open(newunit=fd,file=path,status="new",action="write",iostat=e)')
      call put('if(e/=0)error stop "cannot create CSV, choose a new filename"')
      call put('do j=0,size(data)-1,cols')
      call put('write(fd,''(*(es25.16e3,:,","))'',iostat=e)data(j:j+cols-1)')
      call put('if(e/=0)then')
      call put('close(fd,status="delete",iostat=e)')
      call put('error stop "cannot write CSV"')
      call put('end if')
      call put('end do')
      call put('close(fd)')
      call put('end subroutine')
    end if
  end subroutine
