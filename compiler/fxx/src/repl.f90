! Compiled REPL. Each successful state change commits one private snapshot.
! Previous source supplies declarations, while previous effects are skipped.
program repl
  use iso_fortran_env,only:input_unit,output_unit,error_unit,iostat_end,iostat_eor
  implicit none
  type row
    character(:),allocatable::value
  end type
  type(row),allocatable::history(:)
  integer,allocatable::units(:)
  character(:),allocatable::s,first
  character(4096)path
  character(32)setting,engine
  character(:),allocatable :: launch
  character(*),parameter::run='"$FPLUS_FRONT" "$FPLUS_CELL" session "$FPLUS_CELL.f90" "$FPLUS_CELL.kernel"'
  character(*),parameter::native='"$FPLUS_SESSION_FC" -O0 -g -fcheck=all -ftrapv -ffp-contract=off '// &
    '-J "$FPLUS_SESSION_DIR" -c "$FPLUS_CELL.f90" -o "$FPLUS_CELL.o" && '// &
    '"$FPLUS_SESSION_FC" "$FPLUS_CELL.o" -o "$FPLUS_CELL.exe" && "$FPLUS_CELL.exe"'
  logical handled
  integer n,i,j,k,nb,u,ios,rc,exitcode,inspect
  integer(8) t0,t1,rate
  logical timed
  logical multi,persist,expr,prompt
  call get_environment_variable('FPLUS_CELL',path,status=rc)
  if(rc/=0.or.len_trim(path)==0)error stop 'missing cell file'
  call get_environment_variable('FPP_REPL_ENGINE',engine)
  if(engine/='native'.and.engine/='direct')engine='auto'
  call get_environment_variable('FPLUS_PROMPT',setting)
  prompt=setting=='1';n=0;nb=0
  allocate(history(64),units(64))
  if(prompt)write(*,'(a)')'F++ 1.4-dev | Enter an expression or :help'
  timed=.false.
  session: do
    k=0;multi=.false.;inspect=0
    do
      if(prompt)then
        write(output_unit,'(a)',advance='no')merge('... ','>>> ',multi)
        flush(output_unit)
      end if
      call getline(s,ios)
      if(ios==iostat_end)exit session
      if(ios/=iostat_eor)then
        write(error_unit,'(a)')'invalid input line'
        cycle session
      end if
      if(len_trim(s)==0)then
        if(multi)exit
        cycle session
      end if
      if(k==0)then
        first=trim(adjustl(s))
        if(first(1:1)=='#')cycle session
        if(first(1:1)==':')then
          select case(first)
          case(':quit',':q');exit session
          case(':reset')
            call forget(0);nb=0
          case(':undo')
            if(nb>0)then
              call forget(units(nb));nb=nb-1
            end if
          case(':engine')
            write(output_unit,'(a)')trim(engine)
          case(':engine direct',':engine auto',':engine native')
            engine=first(9:)
          case(':history')
            do j=1,nb
              write(*,'(i0,2a)')j,'  ',history(units(j)+1)%value
            end do
          case(':time')
            timed=.not.timed
            if(timed)write(*,'(a)')'timing on'
            if(.not.timed)write(*,'(a)')'timing off'
          case(':vars')
            inspect=1
          case(':list')
            do i=1,n
              write(*,'(a)')history(i)%value
            end do
          case default
            if(index(first,':type ')==1)then
              inspect=2
            else
              write(*,'(a)')'Enter an expression, statement or indented block. A blank line ends a block.', &
                'Successful changes are kept in this session. :undo and :reset cannot undo external file writes.', &
                ':engine [auto|direct|native] :history :vars :type expression :time :list :undo :reset :quit'
            end if
          end select
          if(inspect/=0)exit
          cycle session
        end if
        multi=first(len(first):)==':'
      end if
      if(n+k==size(history))call grow()
      k=k+1;history(n+k)%value=s
      if(.not.multi)exit
    end do
    if(inspect==0)then
      call classify(first,multi,persist,expr)
    else
      persist=.false.;expr=.false.
    end if
    call system_clock(t0,rate)
    open(newunit=u,file=trim(path)//'.info',status='replace',action='write')
    write(u,*)n,nb,merge(1,0,persist)-inspect
    close(u)
    open(newunit=u,file=trim(path),status='replace',action='write')
    do j=1,n
      write(u,'(a)')history(j)%value
    end do
    if(inspect==2)then
      write(u,'(a)')'fpp_inspect_expression = '//first(7:)
    else if(expr)then
      write(u,'(a)')'print('//first//')'
    else
      do j=1,k
        write(u,'(a)')history(n+j)%value
      end do
    end if
    write(u,'(a)')'assert 1'
    close(u)
    ! A marker belongs to exactly one transaction. The front end writes it
    ! only when evaluation or inspection already ran. A fallback compiles
    ! the generated host source directly, with all runtime checks enabled.
    inquire(file=trim(path)//'.kernel.evaluated',exist=handled)
    if(handled)then
      open(newunit=u,file=trim(path)//'.kernel.evaluated',status='old')
      close(u,status='delete')
    end if
    launch='FPP_REPL_ENGINE='//trim(engine)//' '//run
    call execute_command_line(launch,wait=.true.,exitstat=exitcode,cmdstat=rc)
    if(rc/=0)error stop 'unable to run compiler'
    if(exitcode==0)then
      inquire(file=trim(path)//'.kernel.evaluated',exist=handled)
      if(.not.handled)then
        call execute_command_line(native,wait=.true.,exitstat=exitcode,cmdstat=rc)
        if(rc/=0)error stop 'unable to execute native cell'
      end if
    end if
    if(timed)then
      call system_clock(t1)
      write(error_unit,'(a,f0.3,a)')'cell ',1000.0_8*(t1-t0)/rate,' ms'
    end if
    if(exitcode==0.and.persist)then
      nb=nb+1;units(nb)=n;n=n+k
    else
      do j=1,k
        deallocate(history(n+j)%value)
      end do
    end if
    flush(output_unit);flush(error_unit)
  end do session
contains
  subroutine getline(text,io)
    character(:),allocatable,intent(out)::text
    integer,intent(out)::io
    integer m
    character(4096)chunk
    text=''
    do
      read(input_unit,'(a)',advance='no',iostat=io,size=m)chunk
      if(io/=0.and.io/=iostat_eor.and.io/=iostat_end)return
      if(len(text)+m>16777216)then
        if(io==0)read(input_unit,'(a)',iostat=io)chunk
        io=1;return
      end if
      text=text//chunk(:m)
      if(io/=0)exit
    end do
    if(io==iostat_end.and.len(text)>0)io=iostat_eor
    if(len(text)>0)then
      if(text(len(text):)==achar(13))text=text(:len(text)-1)
    end if
  end subroutine
  subroutine forget(last)
    integer,intent(in)::last
    integer j
    do j=last+1,n
      if(allocated(history(j)%value))deallocate(history(j)%value)
    end do
    n=last
  end subroutine
  subroutine grow()
    type(row),allocatable::larger(:)
    integer,allocatable::marks(:)
    integer j
    allocate(larger(2*size(history)),marks(2*size(history)))
    do j=1,size(history)
      call move_alloc(history(j)%value,larger(j)%value)
    end do
    marks(:nb)=units(:nb)
    call move_alloc(larger,history);call move_alloc(marks,units)
  end subroutine
  subroutine classify(text,block,keep,expression)
    character(*),intent(in)::text
    logical,intent(in)::block
    logical,intent(out)::keep,expression
    character(*),parameter::names='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_0123456789'
    character(:),allocatable::word,rest
    character quote,ch
    integer p,i,nesting
    nesting=0
    keep=block;expression=.false.
    if(block)return
    p=verify(text,names)
    if(p==0)p=len(text)+1
    word=text(:p-1);rest=adjustl(text(p:))
    select case(word)
    case('from','import')
      keep=.true.;return
    case('print','assert','save_csv','write_text','write_bytes')
      return
    end select
    if(any([(index(rest,trim(action(i)))==1,i=1,6)]))then
      keep=.true.;return
    end if
    quote=' '
    do i=1,len(text)
      ch=text(i:i)
      if(quote/=' ')then
        if(ch==quote)quote=' '
      else if(ch=='"'.or.ch=="'")then
        quote=ch
      else if(ch=='#')then
        exit
      else if(ch=='('.or.ch=='[')then
        nesting=nesting+1
      else if(ch==')'.or.ch==']')then
        nesting=max(0,nesting-1)
      else if(ch=='='.and.nesting==0)then
        if(i>1)then
          if(index('><!=',text(i-1:i-1))/=0)cycle
        end if
        if(i<len(text))then
          if(text(i+1:i+1)=='=')cycle
        end if
        keep=.true.;return
      end if
    end do
    expression=.true.
  end subroutine
  function action(i)result(t)
    integer,intent(in)::i
    character(12)t
    character(12),parameter::values(6)=[character(12)::'.append(','.add(','.remove(','.clear(','.discard(','.reserve(']
    t=values(i)
  end function
end program
