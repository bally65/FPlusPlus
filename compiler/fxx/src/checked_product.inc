  ! Match the typed IR, never source names, file names, constants from an
  ! input data set, or source line numbers. Any unaccounted effect or
  ! externally observed temporary disqualifies this loop nest.
  subroutine plan_checked_products()
    integer i,j
    character(8) setting
    integer rc
    checked_end=0;count_last=0
    if(allocated(last_read))deallocate(last_read)
    if(library.or.session.or.profiling.or.watchpoints.or.export_module)return
    if(.not.any(v(1:nn)%ty==-13))return
    call get_environment_variable("FPP_DISABLE_I32_LOOPS",setting,status=rc)
    if(rc==0.and.setting=="1")return
    allocate(last_read(0:nn));last_read=0
    do i=1,nn
      if(.not.v(i)%live)cycle
      j=v(i)%a
      if(j>0.and.j<=nn)last_read(j)=i
      j=v(i)%b
      if(j>0.and.j<=nn)last_read(j)=i
      select case(v(i)%op)
      case("join","rangestart","iterator","update","loopend","break","continue","setret")
        j=aux(i)
        if(j>0.and.j<=nn)last_read(j)=i
      end select
    end do
  end subroutine

  subroutine generate(i)
    integer,intent(in) :: i
    if(allocated(last_read).and.checked_end==0.and.v(i)%op=="rangestart")call open_checked_product(i)
    if(i>count_last-5.and.i<=count_last)return
    if(emit_checked_count(i))return
    call generate_node(i)
    if(i==checked_end)then
      call put("end if ! checked i32 matrix")
      checked_end=0
    end if
  end subroutine

  subroutine open_checked_product(first)
    integer,intent(in) :: first
    integer,parameter :: max_span=128
    integer :: starts(3),ends(3),iters(3),dim(3),depth,loops_seen,j,u,c,output,write_node
    integer :: last,xy,x,y,a,b,rows,inner,cols,oplus,ii,jj,kk,carry,update,accumulator,initial
    logical :: touched(0:max_span),accumulate
    character(:),allocatable :: args
    if(v(first)%ty/=8)return
    starts=0;ends=0;iters=0;dim=0;touched=.false.
    write_node=0;depth=0;loops_seen=0;last=0;update=0
    do j=first,min(nn,first+max_span)
      if(.not.v(j)%live)cycle
      select case(v(j)%op)
      case("rangestart")
        if(loops_seen/=depth.or.depth==3.or.v(j)%ty/=8)return
        depth=depth+1;loops_seen=depth
        starts(depth)=j
        if(.not.constant(v(j)%a,0,8).or..not.constant(aux(j),1,8))return
        if(v(j)%b<=0.or.v(j)%b>=first)return
        if(v(v(j)%b)%ty/=8.or.axes(v(j)%b)/=0)return
        dim(depth)=v(j)%b
      case("iterator")
        if(depth==0.or.v(j)%ty/=8)return
        if(aux(j)/=starts(depth).or.iters(depth)/=0)return
        iters(depth)=j
      case("put_item")
        if(write_node/=0.or.depth<2)return
        write_node=j
      case("update")
        if(update/=0.or.depth/=3)return
        update=j
      case("loopend")
        if(depth<1)return
        if(aux(j)/=starts(depth))return
        ends(depth)=j;depth=depth-1
        if(depth==0)then
          last=j;touched(j-first)=.true.
          exit
        end if
      case("iop","fetch","carry","copy","item","iconst")
        cycle
      case default
        return
      end select
      touched(j-first)=.true.
    end do
    if(last==0.or.loops_seen/=3.or.any(iters==0).or.write_node==0)return
    if(any(last_read(first:last)>last))return
    accumulate=write_node<ends(3)
    ii=iters(1);rows=dim(1)
    if(accumulate)then
      kk=iters(2);inner=dim(2);jj=iters(3);cols=dim(3)
    else
      jj=iters(2);cols=dim(2);kk=iters(3);inner=dim(3)
    end if
    c=v(write_node)%a
    if(.not.list_operand(c))return
    output=v(write_node)%b
    if(.not.mark_as(output,'item'))return
    if(.not.position(v(output)%a,ii,cols,jj))return
    if(accumulate)then
      if(update/=0.or.write_node<=iters(3))return
      oplus=v(output)%b
      if(.not.arithmetic(oplus,1,4))return
      accumulator=v(oplus)%a
      if(.not.cell(accumulator,c,ii,cols,jj))return
    else
      if(update==0.or.write_node<=ends(3).or.write_node>=ends(2))return
      carry=v(output)%b
      if(.not.mark_as(carry,'carry'))return
      if(carry<=iters(2).or.carry>=starts(3).or.v(carry)%ty/=4)return
      initial=v(carry)%a
      if(.not.constant(initial,0,4))return
      if(v(update)%b/=carry)return
      u=v(update)%a
      if(.not.mark_as(u,'copy'))return
      if(v(u)%ty/=4.or.u<=iters(3))return
      oplus=v(u)%a
      if(.not.arithmetic(oplus,1,4))return
      if(v(oplus)%a/=carry)return
    end if
    xy=v(oplus)%b
    if(.not.arithmetic(xy,3,4))return
    x=v(xy)%a;y=v(xy)%b
    if(x<first.or.y<first)return
    a=v(x)%a;b=v(y)%a
    if(.not.list_operand(a).or..not.list_operand(b))return
    if(a==c.or.b==c)return
    if(name(a)==name(c).or.name(b)==name(c))return
    if(.not.cell(x,a,ii,inner,kk).or..not.cell(y,b,kk,cols,jj))return
    do j=first,last
      if(v(j)%live.and..not.touched(j-first))return
    end do
    ! On an empty or unsupported shape, an out-of-bounds access or a
    ! potentially overflowing product, the original IR executes unchanged.
    args=name(a)//','//name(b)//','//name(c)//','//ref(rows)//','//ref(inner)//','//ref(cols)
    call put('if(.not.fpp_i32_product('//args//','//merge('.true. ','.false.',accumulate)//'))then')
    checked_end=last
  contains
    logical function constant(id,value,width) result(ok)
      integer,intent(in) :: id,value,width
      ok=.false.
      if(id<1.or.id>nn)return
      if(v(id)%op/='iconst'.or.v(id)%ty/=width.or.v(id)%ival/=value)return
      if(id>=first.and.id<=first+max_span)touched(id-first)=.true.
      ok=.true.
    end function
    logical function mark_as(id,op) result(ok)
      integer,intent(in) :: id
      character(*),intent(in) :: op
      ok=.false.
      if(id<first.or.id>last)return
      if(v(id)%op/=op.or..not.v(id)%live)return
      touched(id-first)=.true.
      ok=.true.
    end function
    logical function list_operand(id) result(ok)
      integer,intent(in) :: id
      ok=.false.
      if(id<1.or.id>=first)return
      ok=v(id)%ty==-13.and.v(id)%live
    end function
    logical function arithmetic(id,kind,width) result(ok)
      integer,intent(in) :: id,kind,width
      ok=mark_as(id,'iop')
      if(ok)ok=aux(id)==kind.and.v(id)%ty==width
    end function
    logical function position(id,row,stride,col) result(ok)
      integer,intent(in) :: id,row,stride,col
      integer mul
      ok=arithmetic(id,1,8)
      if(.not.ok)return
      mul=v(id)%a
      ok=arithmetic(mul,3,8)
      if(ok)ok=v(mul)%a==row.and.v(mul)%b==stride.and.v(id)%b==col
    end function
    logical function cell(id,list,row,stride,col) result(ok)
      integer,intent(in) :: id,list,row,stride,col
      ok=mark_as(id,'fetch')
      if(.not.ok)return
      ok=v(id)%a==list.and.v(id)%ty==4
      if(ok)ok=position(v(id)%b,row,stride,col)
    end function
  end subroutine
