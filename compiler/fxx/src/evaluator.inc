! Evaluate small REPL transactions from the same checked graph used by the
! native backends. Unsupported cells are rejected by a side-effect-free pass
! before any read, print or mutation. Native cells share the checkpoint format.
module cell_evaluator
  use tree
  use lower,only:session_type,val
  use iso_fortran_env,only:output_unit
  implicit none
  private
  public :: evaluate_cell
  integer :: fpp_text_max,fpp_container_max,fpp_tensor_max
  include 'runtime/containers_decl.inc'
  include 'runtime/tensor_decl.inc'
  type scalar
    integer(16)::number=0
    real(8)::value=0
    character(:),allocatable::s
    type(fpp_store),allocatable::table
    type(fpp_tensor),allocatable::array
    type(scalar),pointer::field(:)=>null()
  end type
  type(scalar),allocatable::data(:)
contains
  include 'runtime/integers.inc'
  include 'runtime/unsigned.inc'
  include 'runtime/strings.inc'
  include 'runtime/containers.inc'
  include 'runtime/fields.inc'
  include 'runtime/session.inc'
  include 'runtime/session_store.inc'
  include 'runtime/tensor.inc'
  include 'runtime/axis.inc'
  include 'runtime/packed.inc'
  include 'cell_state.inc'
  include 'cell_arrays.inc'
  subroutine fpp_error(message,row)
    character(*),intent(in)::message
    integer,intent(in)::row
    write(error_unit,'(a,i0)')'F++ '//message//' at line ',row
    write(error_unit,'(a,i0)')'  in main at interactive.fplus:',row
    flush(error_unit)
    stop 1,quiet=.true.
  end subroutine

  logical function can_evaluate()
    integer i,j,k
    can_evaluate=.false.
    if(main_end>200000)return
    if(save_frame)then
      do j=1,size(next_frame%ids)
        k=next_frame%ids(j)
        if(.not.supported_cell_value(k))return
      end do
    end if
    do i=past_nodes+1,main_end
      if(.not.v(i)%live)cycle
      if(.not.supported_cell_value(i))return
      do j=1,2
        k=merge(v(i)%a,v(i)%b,j==1)
        if(k==0)cycle
        if(.not.supported_cell_value(k))return
      end do
      if(array_operation(i))then
        if(.not.can_run_array(i))return
        cycle
      end if
      select case(v(i)%op)
      case('member','enum','construct')
        continue
      case('const','iconst','f32','f64','+','-','*','/','realdiv','iop','icast','bit_not','popcount','iabs','abs', &
           'text','concat','repeat','text_len','byte_len','text_at','text_slice','str','bytes','ord','chr','find','hex', &
           'default_key','startswith','endswith','fields','join_fields','count_fields','strip_text', &
           'parse_int','read_text','read_bytes','file_exists','item','assertion','display','length','capacity','clone', &
           'new_store','clear_store','fetch','has','push_item','put_item','add_key','key_at','remove','discard','reserve')
        continue
      case default
        return
      end select
    end do
    can_evaluate=.true.
  end function

  subroutine scalar_state(frame,index,writing)
    type(frame_info),intent(in)::frame
    integer,intent(in)::index
    logical,intent(in)::writing
    integer fd,j,k,io,h
    logical,allocatable::loaded(:)
    integer(8) positions(size(frame%ids)),nbytes,footer
    character(:),allocatable::schema,path
    path=trim(filename)//'.state'//str(index)
    if(writing)then
      open(newunit=fd,file=path,access='stream',form='unformatted',status='replace',action='write',iostat=io)
    else
      open(newunit=fd,file=path,access='stream',form='unformatted',status='old',action='read',iostat=io)
    end if
    if(io/=0)error stop 'cannot open session state'
    call state_schema(fd,'FPP2:'//str(size(frame%ids)),writing)
    if(.not.writing.and.size(positions)>0)then
      inquire(unit=fd,size=nbytes)
      footer=nbytes-8_8*size(positions)+1
      if(footer<=0)error stop 'REPL truncated index'
      read(fd,pos=footer)positions
      if(any(positions<=0).or.any(positions>=footer))error stop 'REPL invalid index'
    end if
    allocate(loaded(0:main_end),source=.false.)
    do j=1,size(frame%ids)
      k=frame%ids(j)
      if(writing)then
        inquire(unit=fd,pos=positions(j))
      else
        if(loaded(k).or..not.supported_cell_value(k))cycle
        loaded(k)=.true.
        read(fd,pos=positions(j))
      end if
      schema=trim(frame%names(j))//'='//session_type(v(k)%ty,v(k)%prec)
      do h=1,count(v(k)%d>0)
        schema=schema//'/'//str(v(k)%d(h))
      end do
      if(v(k)%op=='const')schema=schema//'/literal='//val(k)
      call state_schema(fd,schema,writing)
      if(v(k)%op=='const')cycle
      if(v(k)%d(1)>0)then
        if(.not.writing)then
          allocate(data(k)%array)
          call tensor_allocate(data(k)%array,int(v(k)%d(:axes(k)),8),max(4,v(k)%prec),0)
        end if
        call array_payload(fd,data(k)%array,v(k)%prec,writing)
      else
        call cell_value(fd,data(k),v(k)%ty,v(k)%prec,writing)
      end if
    end do
    if(writing)write(fd)positions
    close(fd,iostat=io)
    if(io/=0)error stop 'cannot close session state'
  end subroutine

  integer(8) function as_index(k,row)result(index)
    integer,intent(in)::k,row
    if(v(k)%ty>0.or.v(k)%prec==0)then
      index=narrow_i(data(k)%number,8,row)
    else
      index=integral_i(data(k)%value,8,row)
    end if
  end function

  subroutine text_step(i,a,b,row)
    integer,intent(in)::i,a,b,row
    integer k,j
    integer(8) idx(3)
    logical bytes,exists
    bytes=v(a)%ty==bytes_kind
    associate(x=>data(a),y=>data(b),z=>data(i))
      select case(v(i)%op)
      case('text')
        z%s=text_of(i)%text
        if(len(z%s)>text_cap)call fpp_error('text size limit',row)
        call validate_utf8(z%s,row)
      case('fields')
        allocate(z%table)
        if(b==0)then
          call fpp_split(x%s,'',aux(i),row,z%table)
        else
          call fpp_split(x%s,y%s,aux(i),row,z%table)
        end if
      case('count_fields')
        allocate(z%table)
        call fpp_counts(x%table,row,z%table)
      case('join_fields');call fpp_join(x%table,y%s,row,z%s)
      case('startswith','endswith')
        z%value=merge(1.0_8,0.0_8,fpp_edge(x%s,y%s,v(i)%op=='endswith'))
      case('strip_text');call fpp_strip(x%s,row,z%s)
      case('concat');call join_text(x%s,y%s,row,z%s)
      case('repeat');call times_text(x%s,as_index(b,row),row,z%s)
      case('byte_len','text_len')
        if(v(i)%op=='byte_len'.or.bytes)then
          z%number=len(x%s)
        else
          z%number=count_chars(x%s,row)
        end if
      case('text_at')
        if(bytes)then
          k=checked_byte(as_index(b,row),len(x%s),row);z%number=iachar(x%s(k:k))
        else
          call char_at(x%s,as_index(b,row),row,z%s)
        end if
      case('text_slice')
        k=b
        do j=3,1,-1
          idx(j)=as_index(v(k)%b,row);k=v(k)%a
        end do
        call text_section(x%s,bytes,aux(i),idx(1),idx(2),idx(3),row,z%s)
      case('str','bytes')
        if(is_text(a))then
          z%s=x%s
          if(v(i)%op=='str'.and.bytes)call validate_utf8(z%s,row)
        else if(v(a)%ty>16)then
          call unsigned_string(x%number,z%s)
        else if(v(a)%ty>0.or.v(a)%prec==0)then
          call number_string(int(x%number,8),z%s)
        else
          call float_string(x%value,z%s)
        end if
      case('ord');z%number=single_cp(x%s,row)
      case('chr');call encode_cp(as_index(a,row),row,z%s)
      case('find');z%number=text_find(x%s,y%s,bytes,row)
      case('hex');call as_hex(x%s,row,z%s)
      case('parse_int')
        if(v(i)%ty>16)then
          z%number=decimal_u(x%s,v(i)%ty-16,row)
        else
          z%number=decimal_i(x%s,v(i)%ty,row)
        end if
      case('read_text','read_bytes');call load_string(x%s,v(i)%op=='read_bytes',row,z%s)
      case('file_exists')
        call check_path(x%s,row);inquire(file=x%s,exist=exists)
        z%value=merge(1.0_8,0.0_8,exists)
      end select
    end associate
  end subroutine

  subroutine write_scalar(k,more)
    integer,intent(in)::k
    logical,intent(in)::more
    character(3) advance
    advance=merge('no ','yes',more)
    associate(x=>data(k))
      if(is_text(k))then
        if(more)then
          write(*,'(a)',advance='no')x%s//' '
        else
          write(*,'(a)')x%s
        end if
      else if(.not.more)then
        select case(v(k)%ty)
        case(1);print *,int(x%number,1)
        case(2);print *,int(x%number,2)
        case(4);print *,int(x%number,4)
        case(8);print *,int(x%number,8)
        case(17:);print *,x%number
        case default
          select case(v(k)%prec)
          case(0);print *,int(x%number)
          case(4);print *,real(x%value,4)
          case default;print *,x%value
          end select
        end select
      else if(v(k)%ty>0.or.v(k)%prec==0)then
        write(*,'(1x,i0,1x)',advance=advance)x%number
      else if(v(k)%prec==4)then
        write(*,'(1x,g0,1x)',advance=advance)real(x%value,4)
      else
        write(*,'(1x,g0,1x)',advance=advance)x%value
      end if
    end associate
  end subroutine

  subroutine collection_step(i,a,b,row)
    integer,intent(in)::i,a,b,row
    integer key,value,h
    integer(8) requested
    if(v(i)%op=='new_store'.or.v(i)%op=='clone')then
      allocate(data(i)%table)
      if(v(i)%op=='new_store')then
        call store_init(data(i)%table,-v(i)%ty)
      else
        call store_copy(data(a)%table,data(i)%table,row)
      end if
      return
    end if
    associate(t=>data(a)%table,z=>data(i))
      select case(v(i)%op)
      case('length');z%number=t%n
      case('capacity');z%number=t%capacity
      case('has');z%value=merge(1.0_8,0.0_8,store_find(t,data(b)%s)/=0)
      case('key_at');h=store_index(t,as_index(b,row),row);z%s=t%keys(h)%text
      case('clear_store');call store_init(t,-v(a)%ty)
      case('reserve')
        requested=as_index(b,row)
        if(requested<0.or.requested>container_cap)call fpp_error("collection item limit",row)
        call store_reserve(t,int(requested),row)
      case('add_key');call store_insert(t,data(b)%s,h,row)
      case('default_key')
        key=v(b)%a;value=v(b)%b
        h=store_find(t,data(key)%s)
        if(h==0)then
          select case(element(a))
          case(1:4,9:12);z%number=data(value)%number
          case(5:6);z%value=data(value)%value
          case(7:8);z%s=data(value)%s
          end select
        else
          select case(element(a))
          case(3);z%number=t%iv32(h)
          case(1,2,4);z%number=t%iv(h)
          case(5:6);z%value=t%rv(h)
          case(7:8);z%s=t%sv(h)%text
          case(9:12);z%number=t%uv(h)
          end select
        end if
      case('remove','discard','fetch')
        if(group(a)==1)then
          h=store_index(t,as_index(b,row),row)
        else if(v(i)%op=='discard')then
          h=store_find(t,data(b)%s)
        else
          h=store_require(t,data(b)%s,row)
        end if
        if(v(i)%op/='fetch')then
          call store_erase(t,h)
        else
          select case(element(a))
          case(3);z%number=t%iv32(h)
          case(1,2,4);z%number=t%iv(h)
          case(5:6);z%value=t%rv(h)
          case(7:8);z%s=t%sv(h)%text
          case(9:12);z%number=t%uv(h)
          end select
        end if
      case('push_item','put_item')
        if(v(i)%op=='push_item')then
          h=t%n+1;value=b
          call store_reserve(t,h,row)
          t%n=h
        else
          key=v(b)%a;value=v(b)%b
          if(group(a)==1)then
            h=store_index(t,as_index(key,row),row)
          else
            call store_insert(t,data(key)%s,h,row)
          end if
        end if
        select case(element(a))
        case(3);t%iv32(h)=int(data(value)%number,4)
        case(1,2,4);t%iv(h)=int(data(value)%number,8)
        case(5:6);t%rv(h)=data(value)%value
        case(7:8);t%sv(h)%text=data(value)%s
        case(9:12);t%uv(h)=data(value)%number
        end select
      end select
    end associate
  end subroutine

  subroutine number_step(i,a,b,row)
    integer,intent(in)::i,a,b,row
    integer w,bits
    real(4) x4,y4
    real(8) x8,y8
    associate(x=>data(a),y=>data(b),z=>data(i))
      w=v(i)%ty;bits=8*mod(w,16)
      select case(v(i)%op)
      case('iconst');z%number=v(i)%ival
      case('iop')
        if(w>16)then
          z%number=checked_u(aux(i),x%number,y%number,w-16,row)
        else
          z%number=checked_i(aux(i),as_index(a,row),as_index(b,row),w,row)
        end if
      case('icast')
        if(w>16)then
          if(v(a)%ty>0)then
            z%number=narrow_u(x%number,w-16,row)
          else
            z%number=integral_u(x%value,w-16,row)
          end if
        else
          if(v(a)%ty>0)then
            z%number=narrow_i(x%number,w,row)
          else
            z%number=integral_i(x%value,w,row)
          end if
        end if
      case('iabs')
        if(w>16)then
          z%number=x%number
        else
          z%number=narrow_i(abs(x%number),w,row)
        end if
      case('bit_not')
        if(w>16)then
          z%number=ibits(not(x%number),0,bits)
        else
          z%number=not(x%number)
        end if
      case('popcount');z%number=popcnt(ibits(x%number,0,bits))
      case('f32','f64')
        if(v(a)%ty>0)then
          if(v(i)%prec==4)then
            z%value=real(x%number,4)
          else
            z%value=real(x%number,8)
          end if
        else
          z%value=x%value
        end if
      case('abs');z%value=abs(x%value)
      case('realdiv');z%value=real(x%number,8)/real(y%number,8)
      case('+','-','*','/')
        if(v(i)%prec==4)then
          x4=real(x%value,4);y4=real(y%value,4)
          select case(v(i)%op)
          case('+');z%value=x4+y4
          case('-');z%value=x4-y4
          case('*');z%value=x4*y4
          case('/');z%value=x4/y4
          end select
        else
          x8=x%value;y8=y%value
          select case(v(i)%op)
          case('+');z%value=x8+y8
          case('-');z%value=x8-y8
          case('*');z%value=x8*y8
          case('/');z%value=x8/y8
          end select
        end if
      end select
    end associate
  end subroutine

  logical function evaluate_cell()
    integer i,a,b,row,fd,io
    character(24) behavior
    evaluate_cell=.false.
    call get_environment_variable("FPP_REPL_ENGINE",behavior)
    if(behavior=="native")return
    if(.not.can_evaluate())then
      if(behavior=='direct')call fpp_error('cell requires native compilation',0)
      return
    end if
    fpp_text_max=text_cap;fpp_container_max=container_cap;fpp_tensor_max=limit
    allocate(data(0:main_end),stat=io)
    if(io/=0)return
    do i=1,main_end
      if(v(i)%op/='const')cycle
      data(i)%value=v(i)%x
      if(v(i)%prec==0)data(i)%number=int(v(i)%x,16)
      if(v(i)%prec==4)data(i)%value=real(v(i)%x,4)
    end do
    if(frame_id>0)call scalar_state(prev_frame,frame_id,.false.)
    do i=past_nodes+1,main_end
      if(.not.v(i)%live)cycle
      a=v(i)%a;b=v(i)%b;row=source_line(v(i)%origin)
      if(array_operation(i))then
        call run_array(i,a,b,row)
        cycle
      end if
      select case(v(i)%op)
      case('const','item');cycle
      case('member','construct','enum');call record_step(i,a,row)
      case('display');call write_scalar(a,aux(i)/=0)
      case('assertion')
        if(v(a)%ty>0)then
          if(data(a)%number==0)call fpp_error('assertion failed',row)
        else
          if(data(a)%value==0)call fpp_error('assertion failed',row)
        end if
      case('iconst','f32','f64','+','-','*','/','realdiv','iop','icast','bit_not','popcount','iabs','abs')
        call number_step(i,a,b,row)
      case('default_key','length','capacity','clone','new_store','clear_store','fetch','has','push_item','put_item', &
           'add_key','key_at','remove','discard','reserve')
        call collection_step(i,a,b,row)
      case default
        call text_step(i,a,b,row)
      end select
      if(v(i)%ty==0.and.v(i)%prec==4)data(i)%value=real(data(i)%value,4)
    end do
    if(save_frame)call scalar_state(next_frame,frame_id+1,.true.)
    flush(output_unit)
    do i=1,main_end
      call free_fields(data(i))
    end do
    deallocate(data)
    evaluate_cell=.true.
  end function
end module
