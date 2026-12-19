include 'evaluator.inc'
program compiler
  use cell_evaluator, only:evaluate_cell
  use parser
  use lower
  use llvm
  implicit none
  character(1024) :: host,device
  character(8) system_option
  logical :: want_header
  integer :: rc
  if(command_argument_count()/=4)error stop 'expected file mode host device'
  call get_command_argument(1,filename,status=rc)
  if(rc/=0)error stop 'path too long'
  call get_command_argument(2,target)
  call get_environment_variable('FPP_GNU_SIGNED_LOWERING',system_option,status=rc)
  gnu_signed_lowering=rc==0.and.system_option=='1'
  watchpoints=target=='debugger'.or.target=='debugger_units'
  profiling=target=='profile'.or.target=='profile_units'
  if(watchpoints)then
    call get_environment_variable('FPP_DEBUG_FOCUS',focus_point,status=rc)
    if(rc==-1)error stop 'source focus is too long'
    if(rc/=0)focus_point=''
  end if
  if(watchpoints.or.profiling)then
    if(index(target,'_units')/=0)then
      target='units'
    else
      target='cpu'
    end if
  end if
  want_header=target=='header'
  export_module=target=='shared'.or.want_header
  if(export_module)target='cpu'
  separate=target=='units'
  if(separate)target='cpu'
  sme_host=target=='sme_host'
  if(sme_host)target='cpu'
  session=target=='session'
  if(session)target='cpu'
  auditing=target=='audit'
  checking=target=='check'.or.auditing
  if(checking)target='cpu'
  call get_command_argument(3,host,status=rc)
  if(rc/=0)error stop 'path too long'
  call get_command_argument(4,device,status=rc)
  if(rc/=0)error stop 'path too long'
  library=target=='opencl'.or.target=='kernel'.or.target=='ir'.or.target=='split'.or.target=='nvvm'
  if(target=='object'.or.target=='adaptive'.or.target=='sme'.or.target=='sme_stride')library=.true.
  call get_environment_variable('FPLUS_SYSTEM',system_option)
  system_mode=system_option=='1'
  call get_environment_variable('FPLUS_FLANG_ARM_ABI',system_option)
  flang_arm_abi=system_option=='1'
  call get_environment_variable('FPP_DENY_UNSAFE',system_option,status=rc)
  deny_unsafe=rc==0.and.system_option=='1'
  call get_environment_variable('FPP_ARRAY_PREVIEW',system_option,status=rc)
  array_preview=rc==0.and.system_option=='1'
  call get_environment_variable('FPP_STABLE_OUTPUT',system_option,status=rc)
  stable_output=rc==0.and.system_option=='1'
  call get_environment_variable('FPP_BORROW_CHECK',system_option,status=rc)
  borrow_check=rc==0.and.system_option=='1'
  call get_environment_variable('FPP_M1',system_option,status=rc)
  m1_profile=rc==0.and.system_option=='1'
  call initialize_tree()
  call parse()
  if(auditing)then
    call audit_templates(trim(device))
    stop 0,quiet=.true.
  end if
  if(checking)call pending_templates(trim(device)//'.unchecked')
  call plan()
  if(want_header)then
    call emit_header(trim(host))
    stop
  end if
  if(sme_host)call plan_sme(trim(device))
  call report_stats()
  if(session)then
    if(inspect_mode/=0)then
      call inspect_cell()
      open(newunit=rc,file=trim(device)//'.evaluated',status='new')
      close(rc)
      stop
    end if
    if(evaluate_cell())then
      open(newunit=rc,file=trim(device)//'.evaluated',status='new')
      close(rc)
      stop
    end if
  end if
  if(target=='split'.or.target=='adaptive')then
    call split_shape(trim(device)//'.shape')
  end if
  if(target=='sme'.or.target=='sme_stride')then
    call emit_sme(trim(host))
    stop
  end if
  if(target=='object')then
    if(direct_map())then
      call emit_ir(trim(host))
      open(newunit=rc,file=trim(device)//'.direct',status='replace')
      close(rc)
      stop
    end if
  end if
  if(target=="opencl")then
    call emit_opencl(trim(host))
  else if(target=="nvvm")then
    call emit_nvvm(trim(host))
  else if(target=="ir")then
    call emit_ir(trim(host))
  else
    call emit(trim(host),trim(device))
  end if
contains
  subroutine report_stats()
    character(8) enabled
    integer i,rc
    integer(int64) bytes
    call get_environment_variable('FPLUS_STATS',enabled,status=rc)
    if(rc/=0.or.enabled/='1')return
    bytes=0
    do i=1,nn
      if(v(i)%material.and.v(i)%d(1)>0.and.v(i)%op/='input'.and.i/=outid) &
        bytes=bytes+int(v(i)%n,int64)*merge(min(16,v(i)%ty),v(i)%prec,v(i)%ty>0)
    end do
    write(error_unit,'(a)')'fpp: target='//trim(target)//' files='//str(nfiles)//' lines='//str(ns)// &
      ' nodes='//str(nn)//' live='//str(count(v(1:nn)%live))//' materialized='//str(count(v(1:nn)%material))// &
      ' procedures='//str(nproc)//' records='//str(nrecords)
    write(error_unit,'(a,i0)')'fpp: static temporary array bytes (sum, not peak)=',bytes
    if(any(v(:nn)%op=='tensor_reduce'))then
      write(error_unit,'(a,i0)')'fpp: explicit lane reductions=',count(v(1:nn)%op=='tensor_reduce'.and.aux(:nn)>1)
      write(error_unit,'(a,i0)')'fpp: fused scalar tensor maps=',fused_maps
    end if
  end subroutine
  subroutine split_shape(file)
    character(*),intent(in)::file
    integer a,b,m,k,n,nc,ng,na,u
    if(nin/=2.or.v(outid)%op/='matmul')call fail('hybrid expects export(x @ w) and two FP32 inputs')
    a=inputs(1);b=inputs(2)
    if(v(outid)%a/=a.or.v(outid)%b/=b.or.v(outid)%prec/=4)call fail('hybrid requires input X then W')
    if(count(v(a)%d>0)/=2.or.count(v(b)%d>0)/=2)call fail('hybrid requires two matrices')
    m=v(a)%d(1);k=v(a)%d(2);n=v(b)%d(2)
    if(m<256.or.mod(m,64)/=0.or.mod(n,128)/=0.or.n<128.or.mod(k,16)/=0.or.k>2048) &
      call fail('hybrid needs M>=256, M/64 N/128 K/16 up to 2048')
    nc=max(16,16*(m/1024));ng=64*(m/256);na=m-nc-ng
    if(target=='adaptive')then
      nc=16
      ng=0
      na=max(32,16*(m/512))
      if(k*n<1024*1024)na=128
    end if
    open(newunit=u,file=file,status='replace')
    write(u,'(6(i0,1x))')m,k,n,nc,ng,na
    close(u)
    v(a)%d(1)=nc;v(a)%n=k*nc
    v(outid)%d(1)=nc;v(outid)%n=n*nc
  end subroutine
end program
