  integer function section_int(id)result(x)
    integer,intent(in)::id
    if(v(id)%op/='const'.or.v(id)%prec/=0)call fail('slice endpoints and step must be compile-time integers')
    x=int(v(id)%x)
  end function
  subroutine section_bounds(first,last,step,n,start,items,inc)
    integer,intent(in)::first,last,step,n
    integer,intent(out)::start,items,inc
    integer stop_at
    inc=1
    if(step/=0)inc=section_int(step)
    if(inc==0)call fail('zero step in slice')
    start=merge(0,n-1,inc>0);stop_at=merge(n,-1,inc>0)
    if(first/=0)then
      start=section_int(first)
      if(start<0)start=n+start
    end if
    if(last/=0)then
      stop_at=section_int(last)
      if(stop_at<0)stop_at=n+stop_at
    end if
    if(start<0.or.start>=n.or.stop_at< -1.or.stop_at>n)call fail('slice out of bounds or empty')
    if(inc>0)then
      if(stop_at<=start)call fail('slice out of bounds or empty')
      items=1+(stop_at-start-1)/inc
    else
      if(stop_at>=start.or.stop_at< -1)call fail('slice out of bounds or empty')
      items=1+(start-stop_at-1)/(-inc)
    end if
  end subroutine
  recursive integer function section_node(base)result(k)
    integer,intent(in)::base
    integer r,axis,j,first,last,step,offset,dyn,sub,part,stride,n,inc,items,start
    integer,allocatable::dims(:),delta(:)
    logical trailing
    character c
    r=count(v(base)%d>0)
    if(r==0)call fail('cannot index scalar')
    if(next()==']')call fail('empty subscript')
    allocate(dims(r),delta(r))
    offset=0;dyn=0;sub=0;stride=v(base)%n;trailing=.false.
    do j=1,r
      axis=v(base)%d(j);stride=stride/axis
      first=0;last=0;step=0
      if(.not.trailing)then
        if(next()/=':')first=expr(1)
      end if
      if(trailing)then
        sub=sub+1;dims(sub)=axis;delta(sub)=stride
        cycle
      end if
      if(eat(':'))then
        c=next()
        if(index(':,]',c)==0)last=expr(1)
        if(eat(':'))then
          if(index(',]',next())==0)step=expr(1)
        end if
        call section_bounds(first,last,step,axis,start,items,inc)
        sub=sub+1;dims(sub)=items;delta(sub)=0
        ! A singleton axis never advances, even for a huge legal step.
        if(items>1)delta(sub)=stride*inc
        offset=offset+start*stride
      else if(v(first)%op=='const'.and.v(first)%prec==0)then
        if(array_preview)then
          n=section_int(first)
          if(n<0)n=n+axis
        else
          n=whole(first,.true.)
        end if
        if(n<0.or.n>=axis)call fail('index out of bounds')
        offset=offset+n*stride
      else
        if(library.or.axes(first)>0.or.v(first)%ty<0)call fail('runtime index requires a program scalar')
        part=add(node(op='index',a=first,prec=8,x=real(axis,real64)))
        if(stride/=1)part=binary('*',part,literal(real(stride,real64),0))
        if(dyn/=0)part=binary('+',dyn,part)
        dyn=part
      end if
      if(eat(']'))then
        trailing=.true.
      else
        if(j==r)call fail('too many indices')
        call need(',')
      end if
    end do
    if(dyn/=0.and.offset/=0)then
      dyn=binary('+',dyn,literal(real(offset,real64),0));offset=0
    end if
    if(sub==0)then
      k=add(node(op='at',a=base,b=dyn,x=real(offset,real64),prec=v(base)%prec,ty=v(base)%ty))
    else if(dyn==0.and.sub==1.and.delta(1)==1)then
      k=add(node(op='slice',a=base,x=real(offset,real64),d=[dims(1),0,0],prec=v(base)%prec,ty=v(base)%ty))
    else
      k=add(node(op='section',a=base,b=dyn,x=real(offset,real64),d=padded(dims(:sub)), &
          stride=delta(:sub),prec=v(base)%prec,ty=v(base)%ty))
    end if
  end function
