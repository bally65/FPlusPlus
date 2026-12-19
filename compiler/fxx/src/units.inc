  ! The shared module describes the typed ABI and runtime. Each source
  ! module implements a disjoint set of procedures in a Fortran submodule.
  ! Local node numbers keep unrelated bodies stable after edits.
  function local_number(i)result(t)
    integer,intent(in)::i
    character(:),allocatable::t
    t=str(i-unit_offset)
  end function

  subroutine unit_interfaces()
    integer h,j,i
    character(:),allocatable::args
    if(nproc==0)return
    call put('interface')
    do h=1,nproc
      associate(spec=>procs(h))
        unit_offset=spec%first-1
        args='fdep'
        do j=1,spec%argc
          args=args//','//name(spec%params(j))
        end do
        if(caller_result(spec%retval))then
          call put('module recursive subroutine func'//str(h)//'('//args//','//name(spec%retval)//')')
        else
          call put('module recursive function func'//str(h)//'('//args//')result('//name(spec%retval)//')')
        end if
        call put('implicit none')
        call put('integer,intent(in) :: fdep')
        do j=1,spec%argc
          i=spec%params(j)
          call declare(i)
        end do
        call declare(spec%retval)
        if(caller_result(spec%retval))then
          call put('end subroutine')
        else
          call put('end function')
        end if
      end associate
    end do
    call put('end interface')
    unit_offset=0
  end subroutine

  subroutine emit_units(host)
    character(*),intent(in)::host
    integer u,fd,j
    character(:),allocatable::part
    logical present
    call unit_interfaces()
    call io_helpers()
    call matrix_helpers()
    call put('end module fpp_api')
    close(unit)
    open(newunit=fd,file=host//'.sources',status='replace')
    do u=1,nfiles
      part='part'//str(u)
      present=.false.
      do j=1,nproc
        if(owner(procs(j)%header)==u)present=.true.
      end do
      write(fd,'(a)')part//achar(9)//merge('body','only',present)//achar(9)//trim(files(u))
      if(.not.present)cycle
      open(newunit=unit,file=host//'.'//part//'.f90',status='replace')
      call put('submodule(fpp_api) fpp_'//part)
      call put('implicit none')
      call put('contains')
      call procedure_bodies(u)
      call put('end submodule fpp_'//part)
      close(unit)
    end do
    close(fd)
    unit_offset=0;current_first=1
    open(newunit=unit,file=host,status='replace')
    call put('program fplus')
    call put('use fpp_api')
    call put('implicit none')
  end subroutine
