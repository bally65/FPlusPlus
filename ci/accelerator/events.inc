  ! Diagnostic build only. One pair of CUDA events around a single layer.
  ! The normal ten runs use the original, unmodified host and no extra sync.
  integer(c_int) function timed_launch(fn,x,y,z,bx,by,bz,shared,stream,params,extra)result(rc)
    type(c_ptr),value :: fn,stream,params,extra
    integer(c_int),value :: x,y,z,bx,by,bz,shared
    type(c_ptr) :: a,b
    real(c_float) :: elapsed
    integer(c_int) :: cleanup
    interface
      integer(c_int) function create_event(e,flags)bind(c,name="cuEventCreate")
        import
        type(c_ptr) :: e
        integer(c_int),value :: flags
      end function
      integer(c_int) function record_event(e,q)bind(c,name="cuEventRecord")
        import
        type(c_ptr),value :: e,q
      end function
      integer(c_int) function wait_event(e)bind(c,name="cuEventSynchronize")
        import
        type(c_ptr),value :: e
      end function
      integer(c_int) function interval(t,first,last)bind(c,name="cuEventElapsedTime")
        import
        real(c_float) :: t
        type(c_ptr),value :: first,last
      end function
      integer(c_int) function destroy_event(e)bind(c,name="cuEventDestroy_v2")
        import
        type(c_ptr),value :: e
      end function
    end interface
    rc=create_event(a,0_c_int)
    if(rc/=0)return
    rc=create_event(b,0_c_int)
    if(rc==0)then
      rc=record_event(a,stream)
      if(rc==0)rc=launch(fn,x,y,z,bx,by,bz,shared,stream,params,extra)
      if(rc==0)rc=record_event(b,stream)
      if(rc==0)rc=wait_event(b)
      if(rc==0)rc=interval(elapsed,a,b)
      if(rc==0)print '(a,3(1x,i0))',"GPU_EVENT",x,bx,nint(elapsed*1000000.0_c_double,kind=c_int64_t)
      cleanup=destroy_event(b)
      if(rc==0)rc=cleanup
    end if
    cleanup=destroy_event(a)
    if(rc==0)rc=cleanup
  end function
