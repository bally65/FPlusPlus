  ! AAPCS64 passes a non-HFA aggregate over 16 bytes indirectly. Some
  ! versions of Flang emit LLVM byval for a Fortran VALUE dummy here, placing
  ! it on the stack instead of in a pointer register. Pass a private local
  ! copy by reference. Do not change homogeneous float aggregates (1..4).
  recursive subroutine abi_layout(t,p,bytes,alignment,homogeneous)
    integer,intent(in)::t,p
    integer(8),intent(out)::bytes
    integer,intent(out)::alignment,homogeneous
    integer(8)n
    integer a,h,i,id
    homogeneous=0
    if(t==0)then
      bytes=p;alignment=p;homogeneous=p;return
    else if(t>0.or.t==ptr_kind)then
      alignment=merge(8,t,t==ptr_kind);bytes=alignment;return
    end if
    id=record_key-t;alignment=1;bytes=0
    do i=1,records(id)%n
      call abi_layout(records(id)%ty(i),records(id)%prec(i),n,a,h)
      if(i==1)homogeneous=h
      if(homogeneous/=h)homogeneous=0
      if(bytes>2147483647_8.or.n>2147483647_8)call fail('C layout exceeds supported size')
      alignment=max(a,alignment)
      bytes=((bytes+a-1)/a)*a+n
    end do
    bytes=((bytes+alignment-1)/alignment)*alignment
    if(bytes>4*homogeneous)homogeneous=0
  end subroutine
  logical function indirect_c(t,p)result(yes)
    integer,intent(in)::t,p
    integer(8)n
    integer a,h
    yes=.false.
    if(.not.flang_arm_abi)return
    if(t>=record_key.or.t<=tensor_key)return
    if(.not.records(record_key-t)%interop)return
    call abi_layout(t,p,n,a,h)
    yes=n>16.and.h==0
  end function

  logical function is_fn_type(t)result(ok)
    integer,intent(in)::t
    ok=.false.
    if(t<record_key.and.t>tensor_key)ok=records(record_key-t)%callable
  end function

  logical function matches_callback(id,h)result(ok)
    integer,intent(in)::id,h
    integer n
    n=procs(h)%argc
    ok=.false.
    if(procs(h)%foreign)return
    if(ubound(records(id)%arg_ty,1)/=n)return
    if(any(procs(h)%ty(:n)/=records(id)%arg_ty))return
    if(any(procs(h)%prec(:n)/=records(id)%arg_prec))return
    ok=.true.
  end function

  subroutine ffi_wrapper(h)
    integer,intent(in)::h
    integer i,t,p,j,r
    character(:),allocatable::decl,formal,args,item,src,kind,f,loc,ret
    associate(s=>procs(h))
      loc=str(source_line(s%header));f='fpp_raw'//str(h)
      formal='';args=''
      call put('block')
      do i=1,s%argc
        if(i>1)then
          formal=formal//','
          args=args//','
        end if
        item='arg'//str(i)
        t=s%ty(i);src=name(s%params(i))
        formal=formal//item
        if(t==text_kind)then
          args=args//src//'//c_null_char'
        else if(t==bytes_kind)then
          formal=formal//',len'//str(i)
          args=args//src//',len('//src//',kind=c_size_t)'
        else if(t<=tensor_key)then
          formal=formal//',len'//str(i)
          args=args//buffer_name(s%params(i))//',size('//buffer_name(s%params(i))//',kind=c_size_t)'
        else if(indirect_c(t,s%prec(i)))then
          call put(storage_name(t,s%prec(i),.false.)//' :: private'//str(i))
          args=args//'private'//str(i)
        else if(is_fn_type(t))then
          call put('type(c_funptr) :: cb'//str(i))
          args=args//'cb'//str(i)
        else
          args=args//src
        end if
      end do
      if(s%like_arg>0)then
        formal=formal//',dest,nout'
        args=args//','//buffer_name(s%retval)//',size('//buffer_name(s%retval)//',kind=c_size_t)'
        call put('integer(c_int) :: native_status')
        call put('character(90) :: native_message')
      end if
      call put('interface')
      if(s%sub)then
        call put('subroutine '//f//'('//formal//')bind(c,name='//fstring(trim(s%symbol))//')')
      else
        call put('function '//f//'('//formal//')bind(c,name='//fstring(trim(s%symbol))//')result(res)')
      end if
      call put('import')
      call put('implicit none')
      do i=1,s%argc
        item='arg'//str(i)
        t=s%ty(i);p=s%prec(i)
        if(t==text_kind.or.t==bytes_kind)then
          call put('character(kind=c_char),intent(in)::'//item//'(*)')
        else if(t<=tensor_key)then
          call put('real('//str(p)//'),intent(in)::'//item//'(*)')
        else if(indirect_c(t,p))then
          call put(storage_name(t,p,.false.)//',intent(inout)::'//item)
        else if(is_fn_type(t))then
          call put('type(c_funptr),value::'//item)
        else
          call put(storage_name(t,p,.false.)//',value::'//item)
        end if
        if(t==bytes_kind.or.t<=tensor_key)call put('integer(c_size_t),value::len'//str(i))
      end do
      if(s%like_arg>0)then
        call put('real('//str(s%prec(0))//'),intent(inout)::dest(*)')
        call put('integer(c_size_t),value::nout')
        call put('integer(c_int)::res')
        call put('end function')
      else if(s%sub)then
        call put('end subroutine')
      else
        kind=storage_name(s%ty(0),s%prec(0),.false.)
        if(s%ty(0)==text_kind)kind='type(c_ptr)'
        call put(kind//'::res')
        call put('end function')
      end if
      call put('end interface')
      do i=1,s%argc
        t=s%ty(i);src=name(s%params(i))
        if(t==text_kind)then
          call put('if(index('//src//',c_null_char)/=0)call fpp_error("embedded NUL in C string",'//loc//')')
        end if
        if(array_preview.and.t<=tensor_key)then
          call put('if(size('//buffer_name(s%params(i))//')==0)call fpp_error("empty foreign tensor",'//loc//')')
        end if
        if(indirect_c(t,s%prec(i)))call put('private'//str(i)//'='//src)
        if(.not.is_fn_type(t))cycle
        r=record_key-t
        call put('select case('//src//'%field1)')
        do j=1,nproc
          if(.not.matches_callback(r,j))cycle
          call put('case('//str(j)//')')
          call put('cb'//str(i)//'=c_funloc(fpp_callback'//str(j)//')')
        end do
        call put('case default')
        call put('call fpp_error("unsupported C callback",'//loc//')')
        call put('end select')
      end do
      ret=name(s%retval)
      if(s%like_arg>0)then
        src=name(s%params(s%like_arg))
        call put('call tensor_allocate('//ret//',int('//src//'%dims,8),'//str(s%prec(0))//','//loc//')')
        ! The callee borrows a fresh result for the duration of the call.
        ! Even partial writers cannot leak previous contents to the caller.
        call put(buffer_name(s%retval)//'(:)=0')
        call put('native_status='//f//'('//args//')')
        call put('if(native_status/=0)then')
        call put("write(native_message,'(a,i0)')'native tensor call failed with status ',native_status")
        call put('call fpp_error(trim(native_message),'//loc//')')
        call put('end if')
      else if(s%sub)then
        call put('call '//f//'('//args//')')
        call put(ret//'=0')
      else if(s%ty(0)==text_kind)then
        call put('call fpp_from_c('//f//'('//args//'),'//loc//','//ret//')')
      else
        call put(ret//'='//f//'('//args//')')
      end if
      call put('end block')
      call trace_stmt('fpp_depth=fdep-1')
    end associate
  end subroutine

  subroutine ffi_shim(h,external_name)
    integer,intent(in)::h
    logical,intent(in)::external_name
    integer j,t
    character(:),allocatable::args,passed,head,fn,symbol,a
    associate(s=>procs(h))
      args='';passed='';symbol=''
      fn='fpp_callback'//str(h)
      if(external_name)then
        fn='fpp_export'//str(h)
        symbol=',name='//fstring(trim(s%symbol))
      end if
      do j=1,s%argc
        if(j>1)args=args//','
        a='arg'//str(j)
        args=args//a
        if(s%ty(j)==text_kind)then
          passed=passed//',text'//str(j)
        else
          passed=passed//','//a
        end if
      end do
      call put('recursive function '//fn//'('//args//')bind(c'//symbol//')result(res)')
      call put('implicit none')
      do j=1,s%argc
        t=s%ty(j)
        if(t==text_kind)t=ptr_kind
        if(indirect_c(t,s%prec(j)))then
          call put(storage_name(t,s%prec(j),.false.)//',intent(in)::arg'//str(j))
        else
          call put(storage_name(t,s%prec(j),.false.)//',value::arg'//str(j))
        end if
      end do
      call put(storage_name(s%ty(0),s%prec(0),.false.)//'::res')
      call put('integer :: level')
      do j=1,s%argc
        if(s%ty(j)==text_kind)call put('character(:),allocatable::text'//str(j))
      end do
      call trace_local()
      call trace_connect()
      do j=1,s%argc
        if(s%ty(j)==text_kind)call put('call fpp_from_c(arg'//str(j)//','//str(source_line(s%header))//',text'//str(j)//')')
      end do
      call trace_stmt('level=fpp_depth+1;fpp_line(level)='//str(source_line(s%header)))
      if(caller_result(s%retval))then
        call put('call func'//str(h)//'(level'//passed//',res)')
      else
        call put('res=func'//str(h)//'(level'//passed//')')
      end if
      call put('end function')
    end associate
  end subroutine

  subroutine ffi_helpers()
    integer i,j,h,t
    logical,allocatable::needed(:)
    logical strings
    allocate(needed(nproc))
    needed=.false.;strings=.false.
    do h=1,nproc
      if(.not.procs(h)%foreign.and..not.procs(h)%exposed)cycle
      if(any(procs(h)%ty==text_kind))strings=.true.
      if(.not.procs(h)%foreign)cycle
      do j=1,procs(h)%argc
        t=procs(h)%ty(j)
        if(.not.is_fn_type(t))cycle
        do i=1,nproc
          if(matches_callback(record_key-t,i))needed(i)=.true.
        end do
      end do
    end do
    if(strings)call runtime_part('c_text.inc')
    do h=1,nproc
      if(needed(h))call ffi_shim(h,.false.)
      if(export_module.and.procs(h)%exposed)call ffi_shim(h,.true.)
    end do
  end subroutine

  function header_type(t,p)result(s)
    integer,intent(in)::t,p
    character(:),allocatable::s
    select case(t)
    case(0)
      s='float'
      if(p==8)s='double'
    case(1,2,4,8);s='int'//str(t*8)//'_t'
    case(text_kind);s='const char *'
    case(ptr_kind);s='void *'
    case default
      if(t>=record_key.or.t<=tensor_key)call fail('no C representation')
      s='fpp_'//trim(records(record_key-t)%name)
    end select
  end function

  subroutine emit_header(destination)
    character(*),intent(in)::destination
    integer fd,h,i,j
    character(:),allocatable::s,key
    if(.not.any(procs(:nproc)%exposed))call fail('header requires an unsafe export')
    open(newunit=fd,file=destination,status='replace')
    write(fd,'(a)')'/* Generated by F++ C ABI v1. Rebuild this header with the library. */', &
      '#pragma once','#include <stdint.h>','#include <stddef.h>','#ifdef __cplusplus','extern "C" {','#endif'
    do h=1,nrecords
      if(.not.records(h)%interop)cycle
      do i=1,h-1
        if(records(i)%interop.and.records(h)%name==records(i)%name)call fail('duplicate C record name')
      end do
      key='fpp_'//trim(records(h)%name)
      write(fd,'(a)')'typedef struct '//key//' {'
      do i=1,records(h)%n
        s=header_type(records(h)%ty(i),records(h)%prec(i))
        write(fd,'(a)')'    '//s//' field_'//trim(records(h)%fields(i))//';'
      end do
      write(fd,'(a)')'} '//key//';'
    end do
    do h=1,nproc
      associate(spec=>procs(h))
        if(.not.spec%exposed)cycle
        s=header_type(spec%ty(0),spec%prec(0))//' '//trim(spec%symbol)//'('
        if(spec%argc==0)s=s//'void'
        do j=1,spec%argc
          if(j>1)s=s//', '
          s=s//header_type(spec%ty(j),spec%prec(j))//' arg'//str(j)
        end do
        write(fd,'(a)')s//');'
      end associate
    end do
    write(fd,'(a)')'#ifdef __cplusplus','}','#endif'
    close(fd)
  end subroutine
