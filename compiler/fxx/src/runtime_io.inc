  ! The launcher supplies the installed runtime directory. Emit a self-contained
  ! program, so an exported host source does not depend on the installation.
  subroutine runtime_part(file,leaf,real_kind)
    integer,intent(in),optional::real_kind
    character(*),intent(in),optional::leaf
    logical omit
    integer pos
    character(*),intent(in)::file
    character(4096) root,buffer
    integer rc,fd
    omit=.false.
    call get_environment_variable('FPLUS_RUNTIME',root,status=rc)
    if(rc/=0.or.len_trim(root)==0)root='src/runtime'
    open(newunit=fd,file=trim(root)//'/'//file,status='old',action='read',iostat=rc)
    if(rc/=0)call fail('cannot locate runtime file '//file)
    do
      read(fd,'(a)',iostat=rc)buffer
      if(rc<0)exit
      if(rc>0)call fail('cannot read runtime file '//file)
      if(present(real_kind))then
        do pos=1,len_trim(buffer)
          if(buffer(pos:pos)=='@')buffer(pos:pos)=achar(48+real_kind)
        end do
      end if
      if(present(leaf))then
        ! Specialize the CPU leaf at emission time. No address of a nested
        ! procedure is taken and the resulting host needs no stack trampoline.
        if(buffer=='interface')omit=.true.
        if(omit)then
          if(buffer=='end interface')omit=.false.
          cycle
        end if
        pos=index(buffer,'call leaf(')
        if(pos>0)buffer=buffer(:pos+4)//leaf//trim(buffer(pos+9:))
      end if
      call put(trim(buffer))
    end do
    close(fd)
  end subroutine
  function int_token(i)result(t)
    integer,intent(in)::i
    character(:),allocatable::t
    character(32)s
    if(v(i)%ty>16)then
      write(s,'(i0)')v(i)%ival
      t='('//trim(s)//'_16)'
      return
    end if
    if(v(i)%ival==-huge(1_int64)-1_int64)then
      t='(-9223372036854775807_8-1_8)'
    else
      write(s,'(i0)')v(i)%ival
      t='('//trim(s)//'_8)'
    end if
    if(v(i)%ty<8)t='int('//t//','//str(v(i)%ty)//')'
  end function
  function location(i)result(t)
    integer,intent(in)::i
    character(:),allocatable::t
    t=str(source_line(v(i)%origin))
  end function
  logical function unit_range(id)result(ok)
    ! With 0 <= i < stop <= INT64_MAX both the trip count and the
    ! post-loop value are representable. Negative stops give zero trips.
    integer,intent(in)::id
    integer a,b,step
    ok=.false.
    if(id<=0.or.id>nn)return
    if(v(id)%op/='rangestart'.or.v(id)%ty/=8)return
    a=v(id)%a;b=v(id)%b;step=aux(id)
    if(min(a,b,step)<1)return
    if(v(a)%op/='iconst'.or.v(a)%ival/=0.or.v(b)%ty/=8)return
    ok=v(step)%op=='iconst'.and.v(step)%ival==1
  end function

  function integer_expression(i,x,y)result(s)
    integer,intent(in)::i
    character(*),intent(in)::x,y
    character(:),allocatable::s,tail
    integer b,width,bits,count
    if(v(i)%op=='iop'.and.aux(i)==1.and.v(i)%ty==8)then
      b=v(i)%b
      if(v(v(i)%a)%op=='iterator'.and.unit_range(aux(v(i)%a)))then
        if((v(b)%op=='const'.and.v(b)%prec==0.and.v(b)%x==1).or. &
           (v(b)%op=='iconst'.and.v(b)%ival==1))then
          s='('//x//'+1_8)'
          return
        end if
      end if
    end if
    ! A scalar literal has no effects. Only valid shifts bypass the dynamic
    ! check. In particular, an unreachable invalid count must not trap here.
    if(v(i)%op=='iop'.and.aux(i)>=9.and.aux(i)<=11)then
      b=v(i)%b;width=mod(v(i)%ty,16);bits=8*width;count=-1
      if(v(b)%op=='iconst')then
        if(v(b)%ival>=0.and.v(b)%ival<bits)count=int(v(b)%ival)
      else if(v(b)%op=='const'.and.v(b)%prec==0)then
        if(v(b)%x>=0.and.v(b)%x<bits)count=int(v(b)%x)
      end if
      if(count>=0)then
        if(v(i)%ty>16)then
          ! The internal unsigned representation has zero high bits.
          s='shiftr(int('//x//',16),'//str(count)//')'
          if(aux(i)==9)s='ibits(shiftl(int('//x//',16),'//str(count)//'),0,'//str(bits)//')'
        else
          select case(aux(i))
          case(9);s='shiftl'
          case(10);s='shiftr'
          case(11);s='shifta'
          end select
          s=s//'(int('//x//','//str(width)//'),'//str(count)//')'
        end if
        return
      end if
    end if
    if(v(i)%ty>16)then
      tail=','//str(v(i)%ty-16)//','//location(i)//')'
      select case(v(i)%op)
      case('iop')
        s='checked_u('//str(aux(i))//',int('//x//',16),int('//y//',16)'//tail
      case('icast')
        if(v(v(i)%a)%ty>0)then
          s='narrow_u(int('//x//',16)'//tail
        else
          s='integral_u(real('//x//',8)'//tail
        end if
      case('bit_not')
        s='ibits(not('//x//'),0,'//str(8*(v(i)%ty-16))//')'
      case('popcount')
        s='int(popcnt('//x//'),16)'
      case('iabs')
        s=x
      case default
        call fail('internal unsigned expression')
      end select
      return
    end if
    tail=','//str(v(i)%ty)//','//location(i)//')'
    select case(v(i)%op)
    case('iop')
      select case(aux(i))
      case(6,7,8,12,13)
        select case(aux(i))
        case(6);s='iand'
        case(7);s='ior'
        case(8);s='ieor'
        case(12);s='min'
        case(13);s='max'
        end select
        s=s//'(int('//x//',8),int('//y//',8))'
      case default
        ! The operation and both signed widths are known at translation.
        ! Any sum, difference or product of two signed 64-bit operands fits
        ! in signed 128 bits. Preserve the per-operation range check and line.
        if(gnu_signed_lowering.and.aux(i)>=1.and.aux(i)<=3.and. &
           v(v(i)%a)%ty>=1.and.v(v(i)%a)%ty<=8.and. &
           v(v(i)%b)%ty>=1.and.v(v(i)%b)%ty<=8)then
          select case(aux(i))
          case(1);s='+'
          case(2);s='-'
          case(3);s='*'
          end select
          s='narrow_i(int('//x//',16)'//s//'int('//y//',16)'//tail
        else if(v(v(i)%b)%ty>16)then
          s='checked_i('//str(aux(i))//',int('//x//',8),narrow_i('//y//',8,'//location(i)//')'//tail
        else
          s='checked_i('//str(aux(i))//',int('//x//',8),int('//y//',8)'//tail
        end if
      end select
    case('icast')
      if(v(v(i)%a)%ty>0)then
        s='narrow_i(int('//x//',16)'//tail
      else
        s='integral_i(real('//x//',8)'//tail
      end if
    case('iabs')
      s='narrow_i(abs(int('//x//',16))'//tail
    case('bit_not')
      s='not(int('//x//',8))'
    case('popcount')
      s='popcnt(int('//x//','//str(v(i)%ty)//'))'
    case('realdiv')
      s='(real('//x//',8)/real('//y//',8))'
      return
    case default
      call fail('internal integer expression')
    end select
    s='int('//s//','//str(v(i)%ty)//')'
  end function
