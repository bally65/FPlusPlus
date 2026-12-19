  subroutine frame_capture(frame)
    type(frame_info),intent(out)::frame
    frame%ids=binding(:nb);frame%names=names(:nb)
  end subroutine
  subroutine session_parse()
    character(4096)cell
    integer rc,fd,first,previous,update,ret
    call get_environment_variable('FPLUS_CELL',cell,status=rc)
    if(rc/=0.or.trim(cell)/=trim(filename))call fail('invalid REPL cell')
    open(newunit=fd,file=trim(cell)//'.info',action='read',status='old',iostat=rc)
    if(rc/=0)call fail('missing REPL transaction')
    read(fd,*,iostat=rc)previous,frame_id,update
    close(fd)
    if(rc/=0)call fail('invalid REPL transaction')
    if(previous<0.or.previous>=modlast(1).or.frame_id<0.or.frame_id>previous)call fail('invalid history size')
    flow=.true.;save_frame=update==1
    call block_parse(1,previous,0,ret)
    if(update<0)inspect_mode=-update
    past_nodes=nn
    call frame_capture(prev_frame)
    first=previous+1
    call block_parse(first,modlast(1),0,ret)
    call frame_capture(next_frame)
  end subroutine
