  logical function array_operation(i)
    integer,intent(in)::i
    integer a,b
    a=v(i)%a;b=v(i)%b
    select case(v(i)%op)
    case('item','construct','enum','member')
      array_operation=.false.
    case('index')
      array_operation=.true.
    case default
      array_operation=axes(i)>0.or.axes(a)>0.or.axes(b)>0.or.is_dynamic(i).or.is_dynamic(a).or.is_dynamic(b)
    end select
  end function

  logical function can_run_array(i)result(ok)
    integer,intent(in)::i
    ok=.true.
    select case(v(i)%op)
    case('arange','zeros','ones','list','reshape','section','at','index','slice','broadcast', &
         'tensor_axis','tensor_wrap','tensor_clone','tensor_init','tensor_at','tensor_put','tensor_dim','tensor_slice', &
         'tensor_pack','tensor_unpack','tensor_qlinear','display','assertion','sum','mean','dot', &
         'matmul','tensor_mat','+','-','*','/','cmp==','cmp/=','cmp<','cmp>','cmp<=','cmp>=','min','max', &
         'relu','f32','f64','abs')
      continue
    case('tensor_reduce')
      select case(text_of(i)%text)
      case('sum','mean','dot','min','max','argmin','argmax')
        continue
      case default
        ok=.false.
      end select
    case('tensor_unary')
      select case(text_of(i)%text)
      case('f32','f64','relu','abs')
        continue
      case default
        ok=.false.
      end select
    case('tensor_bin')
      select case(text_of(i)%text)
      case('+','-','*','/','cmp==','cmp/=','cmp<','cmp>','cmp<=','cmp>=','min','max')
        continue
      case default
        ok=.false.
      end select
    case default
      ok=.false.
    end select
  end function

  subroutine array_args(last,items,row)
    integer,intent(in)::last,row
    integer(8),intent(out)::items(:)
    integer j,k
    k=last
    do j=size(items),1,-1
      if(k<=0)call fpp_error('missing array argument',row)
      items(j)=as_index(v(k)%b,row)
      k=v(k)%a
    end do
  end subroutine

  real(8) function array_number(id,pos)result(x)
    integer,intent(in)::id,pos
    associate(z=>data(id))
      if(allocated(z%array))then
        if(allocated(z%array%x4))then
          x=z%array%x4(pos)
        else
          x=z%array%x8(pos)
        end if
      else if(v(id)%ty>0)then
        x=real(z%number,8)
      else
        x=z%value
      end if
    end associate
  end function

  subroutine array_assign(id,pos,x)
    integer,intent(in)::id,pos
    real(8),intent(in)::x
    associate(z=>data(id)%array)
      if(allocated(z%x4))then
        z%x4(pos)=real(x,4)
      else
        z%x8(pos)=x
      end if
    end associate
  end subroutine

  integer function cells(id)result(n)
    integer,intent(in)::id
    if(.not.allocated(data(id)%array))then
      n=1
    else if(allocated(data(id)%array%x4))then
      n=size(data(id)%array%x4)
    else
      n=size(data(id)%array%x8)
    end if
  end function

  subroutine cell_print(a)
    integer,intent(in)::a
    integer i,n
    associate(x=>data(a)%array)
      n=x%dims(size(x%dims))
      do i=0,cells(a)-1,n
        if(allocated(x%x4))then
          print *,x%x4(i:i+n-1)
        else
          print *,x%x8(i:i+n-1)
        end if
      end do
    end associate
  end subroutine

  subroutine cell_lanes(i,a,p,n,op)
    integer,intent(in)::i,a,p,n
    character(*),intent(in)::op
    real(4) part4(0:31),acc4
    real(8) part8(0:31),acc8
    integer width,prefix,j
    width=aux(i);prefix=n-mod(n,width)
    if(p==4)then
      part4=0;acc4=0
      do j=0,prefix-1
        part4(mod(j,width))=part4(mod(j,width))+real(array_number(a,j),4)
      end do
      do j=0,width-1
        acc4=acc4+part4(j)
      end do
      do j=prefix,n-1
        acc4=acc4+real(array_number(a,j),4)
      end do
      if(op=='mean')acc4=acc4/n
      data(i)%value=acc4
    else
      part8=0;acc8=0
      do j=0,prefix-1
        part8(mod(j,width))=part8(mod(j,width))+array_number(a,j)
      end do
      do j=0,width-1
        acc8=acc8+part8(j)
      end do
      do j=prefix,n-1
        acc8=acc8+array_number(a,j)
      end do
      if(op=='mean')acc8=acc8/n
      data(i)%value=acc8
    end if
  end subroutine

  subroutine cell_reduce(i,a,b,p,row,op)
    integer,intent(in)::i,a,b,p,row
    character(*),intent(in)::op
    integer j,n
    real(4) acc4,t4
    real(8) acc8,t8
    n=cells(a)
    if(b/=0)then
      if(axes(a)/=axes(b))call fpp_error('dot shapes differ',row)
      if(any(data(a)%array%dims/=data(b)%array%dims))call fpp_error('dot shapes differ',row)
    end if
    acc4=0;acc8=0
    select case(op)
    case('sum','mean','dot')
      if(v(i)%op=='tensor_reduce'.and.aux(i)>1)then
        call cell_lanes(i,a,p,n,op)
        return
      end if
      if(p==4)then
        do j=0,n-1
          t4=real(array_number(a,j),4)
          if(b/=0)t4=t4*real(array_number(b,j),4)
          acc4=acc4+t4
        end do
        if(op=='mean')acc4=acc4/n
        data(i)%value=acc4
      else
        do j=0,n-1
          t8=array_number(a,j)
          if(b/=0)t8=t8*array_number(b,j)
          acc8=acc8+t8
        end do
        if(op=='mean')acc8=acc8/n
        data(i)%value=acc8
      end if
    case('min','max','argmin','argmax')
      associate(x=>data(a)%array)
        if(allocated(x%x4))then
          select case(op)
          case('min');data(i)%value=minval(x%x4)
          case('max');data(i)%value=maxval(x%x4)
          case('argmin');data(i)%value=minloc(x%x4,dim=1)-1
          case('argmax');data(i)%value=maxloc(x%x4,dim=1)-1
          end select
        else
          select case(op)
          case('min');data(i)%value=minval(x%x8)
          case('max');data(i)%value=maxval(x%x8)
          case('argmin');data(i)%value=minloc(x%x8,dim=1)-1
          case('argmax');data(i)%value=maxloc(x%x8,dim=1)-1
          end select
        end if
      end associate
    end select
  end subroutine
  real(8) function array_element(op,lhs,rhs,prec)result(z)
    character(*),intent(in)::op
    real(8),intent(in)::lhs,rhs
    integer,intent(in)::prec
    real(4) x,y
    if(prec==4)then
      x=real(lhs,4);y=real(rhs,4)
      select case(op)
      case('+');z=x+y
      case('-');z=x-y
      case('*');z=x*y
      case('/');z=x/y
      case('min');z=min(x,y)
      case('max');z=max(x,y)
      case('relu');z=max(0.0_4,x)
      case('abs');z=abs(x)
      case('f32','f64','broadcast');z=x
      case('cmp==');z=merge(1,0,x==y)
      case('cmp/=');z=merge(1,0,x/=y)
      case('cmp>');z=merge(1,0,x>y)
      case('cmp>=');z=merge(1,0,x>=y)
      case('cmp<');z=merge(1,0,x<y)
      case('cmp<=');z=merge(1,0,x<=y)
      case default;error stop 'unsupported map'
      end select
    else
      select case(op)
      case('+');z=lhs+rhs
      case('-');z=lhs-rhs
      case('*');z=lhs*rhs
      case('/');z=lhs/rhs
      case('min');z=min(lhs,rhs)
      case('max');z=max(lhs,rhs)
      case('relu');z=max(0.0_8,lhs)
      case('abs');z=abs(lhs)
      case('f32','f64','broadcast');z=lhs
      case('cmp==');z=merge(1,0,lhs==rhs)
      case('cmp/=');z=merge(1,0,lhs/=rhs)
      case('cmp>');z=merge(1,0,lhs>rhs)
      case('cmp>=');z=merge(1,0,lhs>=rhs)
      case('cmp<');z=merge(1,0,lhs<rhs)
      case('cmp<=');z=merge(1,0,lhs<=rhs)
      case default;error stop 'unsupported map'
      end select
    end if
  end function

  subroutine cell_map(i,a,b,p,row,op)
    integer,intent(in)::i,a,b,p,row
    character(*),intent(in)::op
    integer,allocatable::left(:),right(:)
    integer j,x,y
    real(8) value
    type(fpp_layout) :: layout
    allocate(left(0),right(0))
    if(allocated(data(a)%array))left=data(a)%array%dims
    if(allocated(data(b)%array))right=data(b)%array%dims
    if(op=='broadcast')right=v(i)%d(:axes(i))
    call tensor_layout(left,right,layout,row)
    call tensor_allocate(data(i)%array,int(layout%dims,8),p,row)
    do j=0,cells(i)-1
      call tensor_offsets(layout,j,size(layout%dims),x,y)
      value=array_element(op,array_number(a,x),array_number(b,y),p)
      call array_assign(i,j,value)
    end do
  end subroutine

  subroutine cell_matmul(i,a,b,p,row)
    integer,intent(in)::i,a,b,p,row
    integer m,k,n,r,c,t,base,lhs,rhs,offset
    type(fpp_layout) :: layout
    real(4) left4
    real(8) left8
    associate(z=>data(i)%array)
      call tensor_product_setup(data(a)%array,data(b)%array,z,p,layout,m,k,n,row)
      do base=0,cells(i)/(m*n)-1
        call tensor_offsets(layout,base,size(layout%dims),lhs,rhs)
        lhs=lhs*m*k;rhs=rhs*k*n
        do r=0,m-1
          offset=(base*m+r)*n
          if(p==4)then
            z%x4(offset:offset+n-1)=0
            do t=0,k-1
              left4=real(array_number(a,lhs+r*k+t),4)
              do c=0,n-1
                z%x4(offset+c)=z%x4(offset+c)+left4*real(array_number(b,rhs+t*n+c),4)
              end do
            end do
          else
            z%x8(offset:offset+n-1)=0
            do t=0,k-1
              left8=array_number(a,lhs+r*k+t)
              do c=0,n-1
                z%x8(offset+c)=z%x8(offset+c)+left8*array_number(b,rhs+t*n+c)
              end do
            end do
          end if
        end do
      end do
    end associate
  end subroutine
  subroutine run_array(i,a,b,row)
    integer,intent(in)::i,a,b,row
    integer p,r,k,j,h,idx,off,n,width
    integer(8),allocatable::dims(:),spec(:,:),args(:)
    integer,allocatable::stride(:)
    integer(8) group_size,sub
    character(:),allocatable :: op,command
    p=max(4,v(i)%prec);r=axes(i)
    op=trim(v(i)%op)
    if(is_dynamic(i).or.r>0)allocate(data(i)%array)
    select case(op)
    case('display')
      call cell_print(a)
    case('assertion')
      do j=0,cells(a)-1
        if(array_number(a,j)==0)call fpp_error('assertion failed',row)
      end do
    case('index')
      sub=as_index(a,row)
      if(sub<0.or.sub>=int(v(i)%x,8))call fpp_error('index out of bounds',row)
      data(i)%value=real(sub,8)
    case('at','section','slice')
      off=int(v(i)%x)
      if(b/=0)off=int(data(b)%value)
      if(op=='at')then
        data(i)%value=array_number(a,off)
        return
      end if
      call tensor_allocate(data(i)%array,int(v(i)%d(:r),8),p,row)
      do j=0,v(i)%n-1
        idx=off+j
        if(op=='section')idx=tensor_pick(j,v(i)%d(:r),v(i)%stride,off)
        call array_assign(i,j,array_number(a,idx))
      end do
    case('list')
      call tensor_allocate(data(i)%array,int(v(i)%d(:r),8),p,row)
      k=a
      do j=v(i)%d(1)-1,0,-1
        h=v(k)%b;width=cells(h)
        do idx=0,width-1
          call array_assign(i,j*width+idx,array_number(h,idx))
        end do
        k=v(k)%a
      end do
    case('tensor_wrap','tensor_clone')
      if(allocated(data(a)%array))then
        call tensor_copy(data(a)%array,data(i)%array,row)
      else
        call tensor_allocate(data(i)%array,[integer(8)::],p,row)
        call array_assign(i,0,array_number(a,0))
      end if
    case('tensor_init','arange','ones','zeros','reshape')
      allocate(dims(r))
      if(op=='tensor_init')then
        call array_args(b,dims,row)
        command=text_of(i)%text
      else
        dims=int(v(i)%d(:r),8)
        command=op
      end if
      n=tensor_count(dims,row)
      if(command=='reshape'.and.n/=cells(a))call fpp_error('reshape changes element count',row)
      call tensor_allocate(data(i)%array,dims,p,row)
      do j=0,n-1
        select case(command)
        case('reshape');call array_assign(i,j,array_number(a,j))
        case('arange');call array_assign(i,j,real(j,8))
        case('ones');call array_assign(i,j,1.0_8)
        case('zeros');call array_assign(i,j,0.0_8)
        end select
      end do
    case('tensor_at','tensor_put')
      allocate(args(axes(a)))
      if(op=='tensor_at')then
        call array_args(b,args,row)
        idx=tensor_index(data(a)%array,args,row)
        data(i)%value=array_number(a,idx)
      else
        call array_args(v(b)%a,args,row)
        idx=tensor_index(data(a)%array,args,row)
        call array_assign(a,idx,array_number(v(b)%b,0))
      end if
    case('tensor_dim')
      select case(text_of(i)%text)
      case('len');data(i)%number=data(a)%array%dims(1)
      case('size');data(i)%number=cells(a)
      case('dim');data(i)%number=tensor_dim(data(a)%array,as_index(b,row),row)
      end select
    case('tensor_slice')
      n=axes(a)
      allocate(args(3*n),spec(4,n),stride(r))
      call array_args(b,args,row)
      spec(1,:)=v(i)%stride;spec(2:4,:)=reshape(args,[3,n])
      call tensor_section(data(a)%array,spec,data(i)%array,stride,off,p,row)
      do j=0,cells(i)-1
        idx=tensor_pick(j,data(i)%array%dims,stride,off)
        call array_assign(i,j,array_number(a,idx))
      end do
    case('tensor_pack')
      group_size=0
      if(b>0)group_size=as_index(b,row)
      call fp_pack(data(a)%array,aux(i),group_size,data(i)%s,row)
    case('tensor_unpack')
      call fp_unpack(data(a)%s,aux(i),r,data(i)%array,row)
    case('tensor_qlinear')
      call fp_linear(data(a)%array,data(b)%s,aux(i),data(i)%array,row)
    case('tensor_axis')
      if(r==0)then
        block
          type(fpp_tensor) one
          call tensor_axis_fold(data(a)%array,as_index(b,row),.false.,text_of(i)%text,p,row,one)
          if(p==8)then
            data(i)%value=one%x8(0)
          else
            data(i)%value=real(one%x4(0),8)
          end if
        end block
      else
        call tensor_axis_fold(data(a)%array,as_index(b,row),aux(i)==1,text_of(i)%text,p,row,data(i)%array)
      end if
    case('matmul','tensor_mat')
      call cell_matmul(i,a,b,p,row)
    case('sum','mean','dot')
      call cell_reduce(i,a,b,p,row,op)
    case('tensor_reduce')
      call cell_reduce(i,a,b,p,row,text_of(i)%text)
    case('tensor_unary','tensor_bin')
      call cell_map(i,a,b,p,row,text_of(i)%text)
    case default
      call cell_map(i,a,b,p,row,op)
    end select
  end subroutine
