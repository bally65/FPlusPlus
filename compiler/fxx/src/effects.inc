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

  function filepath(i)result(s)
    integer,intent(in)::i
    character(:),allocatable::s
    if(aux(i)>0)then
      s='path_arg('//str(aux(i))//')'
    else
      s=fstring(text_of(i)%text)
    end if
  end function

  logical function effect(i)result(yes)
    integer,intent(in)::i
    integer a,b,h
    character(:),allocatable::z,s,tail
    yes=.true.
    a=v(i)%a;b=v(i)%b;z=name(i)
    select case(v(i)%op)
    case('label')
      tail=''
      if(aux(i)>0)tail=",advance='no'"
      s=text_of(i)%text
      if(aux(i)>0)s=s//' '
      call put("write(*,'(a)'"//tail//") "//fstring(s))
    case('display')
      h=count(v(a)%d>0)
      if(aux(i)>0)then
        call put("write(*,'(1x,g0,1x)',advance='no') "//ref(a))
      else if(h>=2)then
        call put('do i=0,'//str(v(a)%n-1)//','//str(v(a)%d(h)))
        call put('print *, '//name(a)//'(i:i+'//str(v(a)%d(h)-1)//')')
        call put('end do')
      else
        call put('print *, '//ref(a))
      end if
    case('assertion')
      s='('//ref(a)//'==0)'
      if(v(a)%d(1)>0)s='any('//s//')'
      call put('if('//s//')error stop "F++ assertion failed at line '//str(source_line(ln))//'"')
    case('branch')
      call put('if('//ref(a)//'/=0)then')
    case('otherwise')
      call put('else')
    case('endbranch')
      call put('end if')
    case('loopstart')
      call put('do')
    case('loopguard')
      call put('if('//ref(a)//'==0)exit')
    case('update')
      call put(name(b)//'='//ref(a))
    case('loopend')
      call put('end do')
    case('save')
      h=merge(v(a)%d(2),1,v(a)%d(2)>0)
      call put('call write_table('//filepath(i)//',real('//name(a)//',8),'//str(h)//')')
    case default
      yes=.false.
    end select
  end function

  subroutine io_helpers()
    if(.not.any(v(:nn)%op=='arg'.or.v(:nn)%op=='csv'.or.v(:nn)%op=='save'))return
    call put('contains')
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
    call put('if(.not.ieee_is_finite(x))error stop "nonfinite number"')
    call put('end function')
    if(any(v(:nn)%op=='csv'))then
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
      call put('if(.not.all(ieee_is_finite(data)))error stop "nonfinite CSV value"')
      call put('open(newunit=fd,file=path,status="new",action="write",iostat=e)')
      call put('if(e/=0)error stop "cannot create CSV, choose a new filename"')
      call put('do j=0,size(data)-1,cols')
      call put('write(fd,''(*(es25.16e3,:,","))'')data(j:j+cols-1)')
      call put('end do')
      call put('close(fd)')
      call put('end subroutine')
    end if
  end subroutine
