  subroutine event(op,a,b,t,extra)
    character(*),intent(in)::op
    integer,intent(in)::a
    integer,intent(in),optional::b,extra
    character(*),intent(in),optional::t
    integer k,z
    if(nv>=size(views))call fail('too many statements')
    z=0
    if(present(b))z=b
    k=add(node(op=op,a=a,b=z))
    if(present(t))text_of(k)%text=t
    if(present(extra))aux(k)=extra
    nv=nv+1;views(nv)=k
  end subroutine

  function quoted()result(t)
    character(:),allocatable::t
    character q
    q=next()
    if(q/='"'.and.q/="'")call fail('expected quoted text')
    idx=idx+1;t=''
    do while(idx<=len_trim(line(ln)))
      if(line(ln)(idx:idx)==q)then
        idx=idx+1
        if(idx>linecap)return
        if(line(ln)(idx:idx)/=q)return
      end if
      t=t//line(ln)(idx:idx);idx=idx+1
    end do
    call fail('missing closing quote')
  end function

  recursive subroutine print_line()
    character(:),allocatable::t
    integer k
    character c
    do
      c=next()
      if(c=='"'.or.c=="'")then
        t=quoted();call event('label',0,t=t)
      else
        k=expr(1);call event('display',k)
      end if
      if(eat(')'))exit
      if(.not.eat(','))call fail('expected ) or ,')
      if(v(views(nv))%op=='label')then
        aux(views(nv))=1
      else
        if(v(k)%d(1)>0)call fail('array must be the last print argument')
        aux(views(nv))=1
      end if
    end do
  end subroutine

  recursive subroutine pathspec(t,arg)
    character(:),allocatable,intent(out)::t
    integer,intent(out)::arg
    integer j
    character c
    c=next();arg=0;t=''
    if(c=='"'.or.c=="'")then
      t=quoted()
      if(len(t)==0.or.len(t)>1024)call fail('invalid path')
    else
      j=expr(1);arg=whole(j,.false.)
    end if
  end subroutine

  recursive integer function csv_node(op)result(k)
    character(*),intent(in)::op
    integer arg,d(3),r,j
    character(:),allocatable::t
    if(library)call fail('CSV requires program mode')
    call pathspec(t,arg)
    d=0
    do r=1,2
      call need(',');j=expr(1);d(r)=whole(j,.false.)
    end do
    call need(')')
    k=add(node(op='csv',d=d,prec=merge(8,4,op=='csv64')))
    aux(k)=arg;text_of(k)%text=t
  end function

  recursive subroutine save_node()
    integer arg,j
    character(:),allocatable::t
    call pathspec(t,arg);call need(',')
    j=expr(1);call need(')')
    if(v(j)%d(1)==0.or.v(j)%d(3)/=0)call fail('save_csv requires vector or matrix')
    call event('save',j,t=t,extra=arg)
  end subroutine

  recursive subroutine range_spec(initial,last,step)
    integer,intent(out)::initial,last,step
    integer vals(3),q,j
    integer(int64) delta,inc
    call need('(')
    j=0
    do
      if(j==3)call fail('too many arguments to range')
      q=expr(1)
      if(v(q)%op/='const'.or.v(q)%prec/=0)call fail('range requires integers')
      j=j+1;vals(j)=int(v(q)%x)
      if(eat(')'))exit
      call need(',')
    end do
    initial=0;step=1
    if(j>=2)initial=vals(1)
    if(j==3)step=vals(3)
    if(step==0)call fail('zero step in range')
    last=vals(min(j,2))
    delta=int(last,int64)-initial;inc=abs(int(step,int64))
    if(delta*sign(1,step)>256*inc)call fail('range exceeds 256 unrolled iterations')
    if(abs(int(last,int64))+inc>huge(0))call fail('range end too large')
    last=last-sign(1,step)
  end subroutine

  subroutine bounds(i,last,margin,beg,finish)
    integer,intent(in)::i,last,margin
    integer,intent(out)::beg,finish
    integer j
    call need(':')
    if(next()/=' ')call fail('unexpected text after colon')
    beg=i+1
    do while(beg<=last)
      if(indent(beg)>=0)exit
      beg=beg+1
    end do
    if(beg>last)call fail('expected block')
    if(indent(beg)/=margin+4)call fail('indent block by four spaces')
    finish=beg
    do while(finish<last)
      j=indent(finish+1)
      if(j>=0.and.j<=margin)exit
      finish=finish+1
    end do
  end subroutine

  integer function merged(cond,left,right)result(k)
    integer,intent(in)::cond,left,right
    if(left==right)then
      k=left;return
    end if
    if(any(v(left)%d/=v(right)%d))call fail('branches have incompatible shapes')
    k=add(node(op='join',a=left,b=right,d=v(left)%d,prec=max(4,v(left)%prec,v(right)%prec)))
    aux(k)=cond
  end function

  recursive subroutine control(id,i,last,margin,ret)
    character(*),intent(in)::id
    integer,intent(inout)::i
    integer,intent(in)::last,margin
    integer,intent(out)::ret
    integer::at,beg,finish,cond,base,j,h,k,left_n,right_n,tret,fret
    integer,allocatable::old(:),left(:),right(:),carry(:),snapshot(:)
    character(63),allocatable::left_name(:),right_name(:)
    character(:),allocatable::var
    logical haselse
    flow=.true.;at=i;ret=0;base=nb
    allocate(old(base));old=binding(:base)
    if(id=='while')then
      ! Pre-bind loop-carried variables. Materialize all next values before updating slots.
      allocate(carry(base),snapshot(base));carry=0;snapshot=0
      do j=i+1,last
        if(indent(j)<0)cycle
        if(indent(j)<=margin)exit
        ln=j;idx=1;var=ident()
        if(.not.eat('='))cycle
        do h=base,scope+1,-1
          if(names(h)/=var.or.carry(h)/=0)cycle
          k=old(h)
          carry(h)=add(node(op='carry',a=k,d=v(k)%d,prec=merge(8,v(k)%prec,v(k)%prec==0)))
          binding(h)=carry(h)
          exit
        end do
      end do
      ln=at;idx=margin+6
      call event('loopstart',0)
      cond=expr(1)
      if(v(cond)%d(1)>0)call fail('while condition must be scalar')
      call bounds(i,last,margin,beg,finish)
      call event('loopguard',cond)
      call block_parse(beg,finish,margin+4,tret)
      if(tret/=0)call fail('return inside while is not supported')
      do j=scope+1,base
        if(carry(j)==0)cycle
        k=binding(j)
        if(any(v(k)%d/=v(carry(j))%d))call fail('loop changes shape')
        snapshot(j)=add(node(op='copy',a=k,d=v(k)%d,prec=v(carry(j))%prec))
        binding(j)=carry(j)
      end do
      do j=scope+1,base
        if(carry(j)/=0)call event('update',snapshot(j),carry(j))
      end do
      call event('loopend',0)
      nb=base;i=finish;ln=i;idx=len_trim(line(i))+1
      return
    end if
    cond=expr(1)
    if(v(cond)%d(1)>0)call fail('if condition must be scalar')
    call bounds(i,last,margin,beg,finish)
    call event('branch',cond)
    call block_parse(beg,finish,margin+4,tret)
    left_n=nb
    allocate(left(left_n),left_name(left_n))
    left=binding(:nb);left_name=names(:nb)
    nb=base;binding(:base)=old
    i=finish;fret=0;haselse=.false.
    if(i<last)then
      if(indent(i+1)==margin)then
        ln=i+1;idx=margin+1
        var=ident()
        if(var=='else')haselse=.true.
        if(var=='elif')then
          call event('otherwise',0)
          i=i+1
          call control('if',i,last,margin,fret)
          haselse=.true.
          goto 160
        end if
      end if
    end if
    if(haselse)then
      i=i+1
      call bounds(i,last,margin,beg,finish)
      call event('otherwise',0)
      call block_parse(beg,finish,margin+4,fret)
      i=finish
    end if
160 if(.not.haselse.and.tret>0.and.i<last)then
      ! A guard return followed by a fall-through body acts as an else.
      call event('otherwise',0)
      call block_parse(i+1,last,margin,fret)
      i=last
    end if
    call event('endbranch',0)
    if((tret==0).neqv.(fret==0))call fail('both if and else must return')
    right_n=nb
    allocate(right(right_n),right_name(right_n))
    right=binding(:nb);right_name=names(:nb)
    nb=base;binding(:base)=old
    if(tret/=0)then
      ret=merged(cond,tret,fret)
    else
      do j=scope+1,base
        binding(j)=merged(cond,left(j),right(j))
      end do
      do j=base+1,left_n
        do h=base+1,right_n
          if(left_name(j)/=right_name(h))cycle
          call assign(trim(left_name(j)),merged(cond,left(j),right(h)))
          exit
        end do
      end do
    end if
    ln=i;idx=len_trim(line(i))+1
  end subroutine
