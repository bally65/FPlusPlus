! Single-threaded source debugger. Only present for an instrumented build.
logical :: dbg_initial=.true.,dbg_step=.true.,dbg_all=.false.,dbg_found=.false.
integer :: dbg_depth=huge(1),dbg_ends=0,dbg_count=0
integer :: dbg_line(128)=0
character(1024) :: dbg_file(128)=''
character(512) :: dbg_requested=''
logical :: dbg_leave=.false.
