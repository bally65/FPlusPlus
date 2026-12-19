  ! Old-style def without a signature is a template. A concrete call in the
  ! source is its best type witness. Otherwise use the real front end on a
  ! representative set of types in a separate, non-emitting compiler process.
  logical function unchecked(j)
    integer,intent(in)::j
    associate(f=>functions(j))
      unchecked=f%record_id==0.and.f%native==0.and..not.f%typed.and..not.f%called.and.f%header>0
    end associate
  end function

  subroutine pending_templates(path)
    character(*),intent(in)::path
    integer i,unit,rc
    do i=1,nf
      if(.not.unchecked(i))cycle
      open(newunit=unit,file=path,status='new',action='write',iostat=rc)
      if(rc/=0)call fail('cannot write template audit')
      write(unit,'(i0)')i
      close(unit)
      return
    end do
  end subroutine

  integer function sample_parameter(pattern,position)result(k)
    integer,intent(in)::pattern,position
    integer p,t,r
    p=4;t=0;r=0
    select case(pattern)
    case(1)
      p=4
    case(2)
      r=1
    case(3)
      r=2
    case(4)
      t=8;p=8
    case(5)
      t=text_kind;p=8
    case(6)
      if(position==1)then
        r=1
      else
        t=8;p=8
      end if
    case(7)
      t=4;p=8
    case(8)
      t=store_code(1,4);p=8
    case(9)
      if(position==1)then
        t=text_kind
      else
        t=8
      end if
      p=8
    case(10)
      p=8
    case(11)
      t=bytes_kind;p=8
    case(12)
      r=3
    case(13)
      t=store_code(2,7);p=8
    case(14)
      r=1;p=8
    case(15)
      r=2;p=8
    case(16)
      if(position==1)r=2
    case(17)
      k=literal(2.0_real64,0)
      return
    case(18)
      if(position==1)then
        t=store_code(1,7)
      else
        t=8
      end if
      p=8
    case(19:)
      if(pattern-18>nrecords)call fail('invalid type witness')
      t=record_key-(pattern-18);p=8
    case default
      call fail('invalid type witness')
    end select
    if(r>0)t=tensor_type(r,p)
    k=add(node(op='formal',prec=p,ty=t))
  end function

  subroutine audit_templates(path)
    character(*),intent(in)::path
    integer,allocatable :: args(:)
    integer first,pattern,kind,unit,rc,j,i,k,attempts
    character(80) option
    character(:),allocatable::curr
    call get_environment_variable('FPLUS_CHECK_WITNESS',option,status=rc)
    if(rc/=0)call fail('missing witness settings')
    read(option,*,iostat=rc)first,pattern
    if(rc/=0)call fail('bad witness settings')
    if(first<1.or.first>nf.or.pattern<1)call fail('bad inline function index')
    open(newunit=unit,file=path,status='replace',action='write',iostat=rc)
    if(rc/=0)call fail('cannot write audit progress')
    allocate(args(maxarg))
    do j=first,nf
      if(.not.unchecked(j))cycle
      ln=functions(j)%header;idx=1
      attempts=merge(18,1,functions(j)%n>0)
      if(functions(j)%n>0)then
        do i=functions(j)%first,functions(j)%last
          curr=trim(line(i)%text)
          if(index(curr,'.')==0)cycle
          if(scan(curr,'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_')==0)cycle
          attempts=18+nrecords
          exit
        end do
      end if
      kind=merge(pattern,1,j==first)
      write(unit,'(4(i0,1x),a)')j,kind,attempts,source_line(ln),trim(functions(j)%name)
      flush(unit)
      args=0
      do i=1,functions(j)%n
        args(i)=sample_parameter(kind,i)
      end do
      k=invoke(j,args,functions(j)%n)
      if(k==0)call fail('missing return')
    end do
    close(unit)
  end subroutine
