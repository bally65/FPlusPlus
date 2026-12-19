  subroutine observer_declarations()
    if(watchpoints)call runtime_part('watch_decl.inc')
    if(profiling)then
      call put('integer,parameter::fp_n='//str(ns))
      call put('integer(8) :: fp_hits(fp_n)=0,fp_ticks(fp_n)=0,fp_previous=0')
      call put('integer(8) :: fp_memory(fp_n)=0')
      call put("character(1) :: fp_sampling='0'")
      call put('interface')
      call put("function fp_rss() bind(c,name='fpp_peak_resident') result(v)")
      call put('use iso_c_binding, only: c_int64_t')
      call put('integer(c_int64_t) :: v')
      call put('end function')
      call put('end interface')
      call put('integer :: fp_sources(fp_n)=0,fp_lines(fp_n)=0,fp_last=0')
      call put('character(1024) :: fp_files('//str(nfiles)//')')
    end if
  end subroutine

  subroutine observer_open()
    integer j,k
    logical,allocatable :: seen(:)
    if(.not.profiling)return
    call put('call get_environment_variable("FPP_PROFILE_MEMORY",fp_sampling)')
    do j=1,nfiles
      if(scan(trim(files(j)),achar(9)//achar(10)//achar(13))/=0)call fail('profile path contains control characters')
      call put('fp_files('//str(j)//')='//fstring(basename_of(j)))
    end do
    allocate(seen(ns),source=.false.)
    do j=1,nn
      if(v(j)%op/='sourcepoint')cycle
      k=v(j)%origin
      if(seen(k))cycle
      seen(k)=.true.
      call put('fp_sources('//str(k)//')='//str(owner(k)))
      call put('fp_lines('//str(k)//')='//str(source_line(k)))
    end do
  end subroutine

  subroutine observer_hit(i)
    integer,intent(in) :: i
    integer k,j,id
    character(:),allocatable :: file,depth,where,label,display,expr,ty
    id=v(i)%origin
    if(profiling)then
      call put('call fpp_profile_enter('//str(id)//')')
      return
    end if
    if(.not.watchpoints)return
    depth='0'
    if(i>main_end)depth='fdep'
    file=fstring(basename_of(owner(id)))
    where=file//','//str(source_line(id))//','//depth
    call put('if(dbg_pause('//where//'))then')
    call put('block')
    call put('use iso_fortran_env,only:error_unit')
    call put('do')
    call put('call dbg_input('//where//')')
    call put('if(dbg_leave)exit')
    k=v(i)%a
    do while(k/=0)
      j=v(k)%b
      label=fstring(text_of(k)%text)
      display=fstring(text_of(k)%text//' = ')
      expr=ref(j)
      call put('if(dbg_all.or.dbg_requested=='//label//')then')
      call put('dbg_found=.true.')
      if(is_dynamic(j))then
        call put("write(error_unit,'(a,*(i0,1x))')"//display//"//'shape ',"//expr//'%dims')
      else if(is_store(j))then
        call put("write(error_unit,'(a,i0)')"//display//"//'length ',"//expr//'%n')
      else if(is_text(j))then
        if(v(j)%ty==text_kind)then
          call put('call dbg_text('//label//','//expr//')')
        else
          call put("write(error_unit,'(a,i0)')"//display//"//'bytes ',len("//expr//')')
        end if
      else if(is_record(j).or.v(j)%ty==ptr_kind.or.axes(j)>0)then
        ty=expression_type(j)
        call put("write(error_unit,'(a)')"//display//'//'//fstring(ty))
      else
        call put("write(error_unit,'(a,g0)')"//display//','//expr)
      end if
      call put('end if')
      k=v(k)%a
    end do
    call put("if(.not.dbg_found)write(error_unit,'(a)')'no matching locals'")
    call put('end do')
    call put('end block')
    call put('end if')
  end subroutine
