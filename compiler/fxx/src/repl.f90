! Compiled notebook for small interactive programs. Source is data; the only
! shell command is constant and does not interpolate user input as shell text.
program repl
  use iso_fortran_env,only:input_unit,output_unit,error_unit,iostat_end,iostat_eor
  implicit none
  integer,parameter::width=2048,rows=4096
  character(width)::history(rows),cell(rows),s,first
  character(4096)::path
  character(*),parameter::run='"$FPLUS_DRIVER" run "$FPLUS_CELL" --cpu'
  integer::n,i,j,k,units(rows),nb,u,ios,rc,exitcode,got,eq
  logical::multi,persist,expr,prompt
  call get_environment_variable('FPLUS_CELL',path,status=rc)
  if(rc/=0.or.len_trim(path)==0)error stop 'missing cell file'
  call get_environment_variable('FPLUS_PROMPT',s)
  prompt=s=='1';n=0;nb=0
  if(prompt)write(*,'(a)')'F++ 1.3 | Enter an expression or :help'
  session: do
    k=0;multi=.false.
    do
      if(prompt)then
        write(output_unit,'(a)',advance='no')merge('... ','>>> ',multi)
        flush(output_unit)
      end if
      read(input_unit,'(a)',advance='no',iostat=ios,size=got)s
      if(ios==iostat_end)exit session
      if(ios/=iostat_eor)then
        read(input_unit,'(a)',iostat=ios)s
        write(error_unit,'(a)')'line too long'
        cycle session
      end if
      if(len_trim(s)==0)then
        if(multi)exit
        cycle session
      end if
      if(n+k+2>=rows)then
        write(error_unit,'(a)')'session limit reached; use :reset'
        cycle session
      end if
      k=k+1;cell(k)=s
      if(k==1)then
        first=adjustl(s)
        if(first(1:1)=='#')cycle session
        if(first(1:1)==':')then
          select case(trim(first))
          case(':quit',':q');exit session
          case(':reset');n=0;nb=0
          case(':undo')
            if(nb>0)then
              n=units(nb);nb=nb-1
            end if
          case(':list')
            do i=1,n
              write(*,'(a)')trim(history(i))
            end do
          case default
            write(*,'(a)')'Enter expressions, assignments, def blocks or imports. Blank line ends a block.', &
              'Assignments, imports and definitions are replayed. :list :undo :reset :quit'
          end select
          cycle session
        end if
        multi=first(len_trim(first):len_trim(first))==':'
      end if
      if(.not.multi)exit
    end do
    persist=index(first,'def ')==1.or.index(first,'from ')==1
    eq=index(first,'=')
    if(eq>1.and.eq<width)then
      if(verify(trim(first(:eq-1)),'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456789')==0 &
          .and.first(eq+1:eq+1)/='=')persist=.true.
    end if
    expr=.not.persist.and..not.multi.and.index(first,'print(')/=1.and.index(first,'assert ')/=1 &
      .and.index(first,'save_csv(')/=1
    open(newunit=u,file=trim(path),status='replace',action='write')
    do j=1,n
      write(u,'(a)')trim(history(j))
    end do
    if(expr)then
      write(u,'(a)')'print('//trim(first)//')'
    else
      do j=1,k
        write(u,'(a)')trim(cell(j))
      end do
    end if
    write(u,'(a)')'assert 1'
    close(u)
    call execute_command_line(run,wait=.true.,exitstat=exitcode,cmdstat=rc)
    if(rc/=0)error stop 'unable to run compiler'
    if(exitcode==0.and.persist)then
      nb=nb+1;units(nb)=n
      history(n+1:n+k)=cell(:k)
      n=n+k
    end if
  end do session
end program
