  function index_arg(k,line_number)result(s)
    integer,intent(in)::k
    character(*),intent(in)::line_number
    character(:),allocatable::s
    ! Runtime iterators are exact integers in the validated range [-2^53+1,2^53-1].
    if(v(k)%ty>16)then
      s='narrow_i('//ref(k)//',8,'//line_number//')'
    else if(v(k)%ty>0.or.v(k)%prec==0.or.v(k)%op=='iterator')then
      s='int('//ref(k)//',8)'
    else
      s='integral_i(real('//ref(k)//',8),8,'//line_number//')'
    end if
  end function
  subroutine emit_literal(z,t,where)
    character(*),intent(in)::z,t,where
    integer first,last
    if(len(t)>text_cap)call fail('text literal exceeds FPP_MAX_TEXT_BYTES')
    if(len(t)<=64)then
      call put(z//'='//fstring(t))
    else
      call put('if(allocated('//z//'))deallocate('//z//')')
      call put('allocate(character('//str(len(t))//')::'//z//')')
      first=1
      do while(first<=len(t))
        last=min(first+63,len(t))
        do while(last<len(t))
          if(iand(iachar(t(last+1:last+1)),192)/=128)exit
          last=last+1
        end do
        call put(z//'('//str(first)//':'//str(last)//')='//fstring(t(first:last)))
        first=last+1
      end do
    end if
    call put('call validate_utf8('//z//','//where//')')
  end subroutine
  logical function text_effect(i)result(handled)
    integer,intent(in)::i
    integer a,b,j,k,p(3)
    character(:),allocatable::z,x,y,s,pos,bytes,op
    handled=.true.;op=trim(v(i)%op)
    a=v(i)%a;b=v(i)%b;z=name(i);pos=location(i)
    bytes='.false.'
    if(v(a)%ty==bytes_kind)bytes='.true.'
    if(a/=0)x=ref(a)
    if(b/=0)y=ref(b)
    select case(op)
    case('text')
      call emit_literal(z,text_of(i)%text,pos)
    case('startswith','endswith')
      s='.false.'
      if(op=='endswith')s='.true.'
      call put(z//'=merge(1.0_4,0.0_4,fpp_edge('//x//','//y//','//s//'))')
    case('strip_text')
      call put('call fpp_strip('//x//','//pos//','//z//')')
    case('concat')
      call emit_text_join(i)
    case('repeat')
      call put('call times_text('//x//','//index_arg(b,pos)//','//pos//','//z//')')
    case('text_len','byte_len')
      if(op=='byte_len'.or.v(a)%ty==bytes_kind)then
        call put(z//'=len('//x//',kind=8)')
      else
        call put(z//'=count_chars('//x//','//pos//')')
      end if
    case('text_at')
      if(v(a)%ty==bytes_kind)then
        call put('i=checked_byte('//index_arg(b,pos)//',len('//x//'),'//pos//')')
        call put(z//'=iachar('//x//'(i:i))')
      else
        call put('call char_at('//x//','//index_arg(b,pos)//','//pos//','//z//')')
      end if
    case('text_slice')
      k=b
      do j=3,1,-1
        p(j)=v(k)%b;k=v(k)%a
      end do
      s=x//','//bytes//','//str(aux(i))
      do j=1,3
        s=s//','//index_arg(p(j),pos)
      end do
      call put('call text_section('//s//','//pos//','//z//')')
    case('text_cmp')
      if(text_of(i)%text=='=='.or.text_of(i)%text=='/=')then
        s='(len('//x//')==len('//y//').and.'//x//'=='//y//')'
        if(text_of(i)%text=='/=')s='.not.'//s
        call put(z//'=merge(1.0_4,0.0_4,'//s//')')
      else
        call put(z//'=merge(1.0_4,0.0_4,string_order('//x//','//y//')'//text_of(i)%text//'0)')
      end if
    case('text_arg')
      s=str(int(v(i)%x))
      if(a/=0)call put('if(command_argument_count()>='//s//')then')
      call put('call text_argument('//s//','//pos//','//z//')')
      if(a/=0)then
        call put('else');call put(z//'='//x);call put('end if')
      end if
    case('str','bytes')
      if(is_text(a))then
        call put(z//'='//x)
        if(op=='str'.and.v(a)%ty==bytes_kind)call put('call validate_utf8('//z//','//pos//')')
      else if(v(a)%ty>16)then
        call put('call unsigned_string('//x//','//z//')')
      else if(v(a)%ty>0.or.v(a)%prec==0)then
        call put('call number_string(int('//x//',8),'//z//')')
      else
        call put('call float_string(real('//x//',8),'//z//')')
      end if
    case('hex')
      call put('call as_hex('//x//','//pos//','//z//')')
    case('ord')
      call put(z//'=single_cp('//x//','//pos//')')
    case('chr')
      call put('call encode_cp('//index_arg(a,pos)//','//pos//','//z//')')
    case('byte_chr')
      call put('call fpp_one_byte('//index_arg(a,pos)//','//pos//','//z//')')
    case('base64_encode')
      call put('call fpp_to_base64('//x//','//pos//','//z//')')
    case('format_shortest')
      call put('call fpp_shortest(real('//x//',8),'//kindstr(a)//','//pos//','//z//')')
    case('format_general')
      call put('call fpp_shortest(real('//x//',8),8,'//pos//','//z//','//index_arg(b,pos)//')')
    case('format_fixed')
      call put('call fpp_decimal(real('//x//',8),'//index_arg(b,pos)//','//pos//','//z//')')
    case('find')
      call put(z//'=text_find('//x//','//y//','//bytes//','//pos//')')
    case('read_text','read_bytes')
      if(op=='read_bytes')bytes='.true.'
      call put('call load_string('//x//','//bytes//','//pos//','//z//')')
    case('writefile')
      call put('call store_string('//x//','//y//','//pos//')')
    case('file_exists')
      call put('block')
      call put('logical :: exists')
      call put('call check_path('//x//','//pos//')')
      call put('inquire(file='//x//',exist=exists)')
      call put(z//'=merge(1.0_8,0.0_8,exists)')
      call put('end block')
    case('parse_int')
      if(v(i)%ty>16)then
        call put(z//'=decimal_u('//x//','//str(v(i)%ty-16)//','//pos//')')
      else
        call put(z//'=decimal_i('//x//','//str(v(i)%ty)//','//pos//')')
      end if
    case('parse_real')
      call put(z//'=numeric('//x//')')
    case default
      handled=.false.
    end select
  end function
