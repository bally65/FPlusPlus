  function element_ref(a,slot)result(out)
    integer,intent(in)::a
    character(*),intent(in)::slot
    character(:),allocatable::out
    select case(element(a))
    case(3)
      out=name(a)//'%iv32('//slot//')'
    case(1,2,4)
      out=name(a)//'%iv('//slot//')'
    case(9:12)
      out=name(a)//'%uv('//slot//')'
    case(5:6)
      out=name(a)//'%rv('//slot//')'
    case(7:8)
      out=name(a)//'%sv('//slot//')%text'
    end select
  end function
  subroutine write_value(dst,src)
    integer,intent(in)::dst,src
    if(is_dynamic(dst))then
      call put('call tensor_copy('//ref(src)//','//name(dst)//','//str(source_line(ln))//')')
    else if(is_store(dst))then
      call put('call store_copy('//ref(src)//','//name(dst)//','//str(source_line(ln))//')')
    else
      call put(name(dst)//'='//ref(src))
    end if
  end subroutine
  logical function container_effect(i)result(handled)
    integer,intent(in)::i
    integer a,b,key,value
    character(:),allocatable::op,x,y,z,where
    handled=.true.;op=trim(v(i)%op);a=v(i)%a;b=v(i)%b
    if(a>0)x=name(a)
    if(b>0)y=ref(b)
    z=name(i);where=location(i)
    select case(op)
    case('fields')
      if(b==0)y="''"
      call put('call fpp_split('//ref(a)//','//y//','//str(aux(i))//','//where//','//z//')')
    case('default_key')
      key=v(b)%a;value=v(b)%b
      call put('i=store_find('//x//','//ref(key)//')')
      call put('if(i==0)then')
      call put(z//'='//ref(value))
      call put('else')
      call put(z//'='//element_ref(a,'i'))
      call put('end if')
    case('join_fields')
      call put('call fpp_join('//x//','//y//','//where//','//z//')')
    case('count_fields')
      call put('call fpp_counts('//x//','//where//','//z//')')
    case('new_store')
      call put('call store_init('//z//','//str(-v(i)%ty)//')')
    case('clear_store')
      call put('call store_init('//x//','//str(-v(a)%ty)//')')
    case('reserve')
      call put('block')
      call put('integer(8) :: requested')
      call put('requested='//index_arg(b,where))
      call put('if(requested<0.or.requested>fpp_container_max)call fpp_error("collection item limit",'//where//')')
      call put('call store_reserve('//x//',int(requested),'//where//')')
      call put('end block')
    case('clone')
      call write_value(i,a)
    case('has')
      call put(z//'=merge(1.0_4,0.0_4,store_find('//x//','//y//')/=0)')
    case('length')
      call put(z//'='//x//'%n')
    case('capacity')
      call put(z//'='//x//'%capacity')
    case('fetch','key_at')
      if(op=='key_at'.or.group(a)==1)then
        call put('i=store_index('//x//','//index_arg(b,where)//','//where//')')
      else
        call put('i=store_require('//x//','//y//','//where//')')
      end if
      if(op=='key_at')then
        call put(z//'='//x//'%keys(i)%text')
      else
        call put(z//'='//element_ref(a,'i'))
      end if
    case('push_item')
      call put('i='//x//'%n+1')
      call put('call store_reserve('//x//',i,'//where//')')
      call put(element_ref(a,'i')//'='//y)
      call put(x//'%n=i')
    case('add_key')
      call put('call store_insert('//x//','//y//',i,'//where//')')
    case('put_item')
      key=v(b)%a;value=v(b)%b
      if(group(a)==1)then
        call put('i=store_index('//x//','//index_arg(key,where)//','//where//')')
      else
        call put('call store_insert('//x//','//ref(key)//',i,'//where//')')
      end if
      call put(element_ref(a,'i')//'='//ref(value))
    case('remove','discard')
      if(group(a)==1)then
        call put('i=store_index('//x//','//index_arg(b,where)//','//where//')')
      else if(op=='discard')then
        call put('i=store_find('//x//','//y//')')
      else
        call put('i=store_require('//x//','//y//','//where//')')
      end if
      call put('call store_erase('//x//',i)')
    case default
      handled=.false.
    end select
  end function
