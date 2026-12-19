  subroutine add_sourcepoint()
    integer j,k
    character(:),allocatable :: file
    k=0
    if(watchpoints.and.len_trim(focus_point)>0)then
      ! Capture locals only at the selected line. Enumerating all locals
      ! at all points in a generated numerical procedure is quadratic.
      file=trim(files(owner(ln)))
      file=file(index(file,'/',back=.true.)+1:)
      if(file//':'//str(source_line(ln))/=focus_point)return
      if(focus_unit/=0.and.owner(ln)/=focus_unit)call fail('ambiguous debug focus')
      focus_unit=owner(ln)
    end if
    if(watchpoints)then
      flow=.true.
      do j=nb,scope+1,-1
        if(binding(j)<=0)cycle
        k=add(node(op='item',a=k,b=binding(j)))
        text_of(k)%text=trim(names(j))
      end do
    end if
    call event('sourcepoint',k)
  end subroutine
  subroutine event(op,a,b,t,extra)
    character(*),intent(in)::op
    integer,intent(in)::a
    integer,intent(in),optional::b,extra
    character(*),intent(in),optional::t
    integer k,z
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
    integer n
    q=next()
    if(q/='"'.and.q/="'")call fail('expected quoted text')
    idx=idx+1;n=0
    allocate(character(len(line(ln)%text)-idx+1)::t)
    do while(idx<=len_trim(line(ln)%text))
      if(line(ln)%text(idx:idx)==q)then
        idx=idx+1
        if(idx>len(line(ln)%text))then
          t=t(:n);return
        end if
        if(line(ln)%text(idx:idx)/=q)then
          t=t(:n);return
        end if
      end if
      n=n+1;t(n:n)=line(ln)%text(idx:idx);idx=idx+1
    end do
    call fail('missing closing quote')
  end function

  recursive subroutine print_line()
    integer k,n,j
    integer,allocatable :: args(:),larger(:)
    ! Finish argument evaluation (including nested calls that may print)
    ! before writing the first character of the containing output line.
    allocate(args(8))
    n=0
    do
      if(n==size(args))then
        allocate(larger(2*n))
        larger(:n)=args
        call move_alloc(larger,args)
      end if
      k=expr(1)
      if(v(k)%ty==ptr_kind)call fail('cannot print an opaque pointer')
      if(is_record(k))call fail('print a struct field')
      if(is_store(k))call fail('print collection elements individually')
      if(v(k)%ty==bytes_kind)call fail('print bytes with hex() or decode with str()')
      n=n+1;args(n)=k
      if(eat(')'))exit
      if(.not.eat(','))call fail('expected ) or ,')
      if(axes(k)>0)call fail('array must be the last print argument')
    end do
    do j=1,n
      call event('display',args(j))
      if(j<n)aux(views(nv))=1
    end do
  end subroutine

  recursive subroutine pathspec(arg,path)
    integer,intent(out)::arg,path
    integer j
    arg=0;path=0
    j=expr(1)
    if(v(j)%ty==text_kind)then
      path=j
    else
      arg=whole(j,.false.)
    end if
  end subroutine

  recursive integer function csv_node(op)result(k)
    character(*),intent(in)::op
    integer arg,path,d(3),r,j,ids(2),chain,p
    logical fixed
    if(library)call fail('CSV requires program mode')
    call pathspec(arg,path)
    d=0;p=merge(8,4,op=='csv64');chain=0;fixed=.false.
    if(eat(','))then
      fixed=.true.
      do r=1,2
        if(r==2)call need(',')
        j=expr(1);ids(r)=j;call require_index(j)
        if(v(j)%op=='const'.and.v(j)%prec==0)then
          d(r)=whole(j,.false.)
        else
          fixed=.false.
        end if
      end do
      if(.not.fixed)chain=items(ids)
    end if
    call need(')')
    if(fixed)then
      k=add(node(op='csv',a=path,d=d,prec=p))
    else
      k=add(node(op='tensor_csv',a=path,b=chain,prec=p,ty=tensor_type(2,p)))
    end if
    aux(k)=arg
  end function

  recursive subroutine save_node()
    integer arg,path,j
    call pathspec(arg,path);call need(',')
    j=expr(1);call need(')')
    if(axes(j)<1.or.axes(j)>2)call fail('save_csv requires vector or matrix')
    if(v(j)%ty/=0.and..not.is_dynamic(j))call fail('save_csv requires real elements, convert explicitly')
    call event('save',j,path,extra=arg)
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
    if(.not.same_shape(v(left)%d,v(right)%d))call fail('branches have incompatible shapes')
    k=add(node(op='join',a=left,b=right,d=v(left)%d,prec=max(4,v(left)%prec,v(right)%prec),ty=result_type(left,right)))
    aux(k)=cond
  end function

  recursive subroutine control(id,i,last,margin,ret)
    character(*),intent(in)::id
    integer,intent(inout)::i
    integer,intent(in)::last,margin
    integer,intent(out)::ret
    integer::at,beg,finish,cond,base,j,h,left_n,right_n,tret,fret
    integer,allocatable::old(:),left(:),right(:)
    character(symbol_width),allocatable::left_name(:),right_name(:)
    character(:),allocatable::var
    logical haselse
    flow=.true.;at=i;ret=0;base=nb
    allocate(old(base));old=binding(:base)
    if(id=='while')then
      finish=at
      do while(finish<last)
        j=indent(finish+1)
        if(j>=0.and.j<=margin)exit
        finish=finish+1
      end do
      call begin_loop(at+1,finish,'')
      call event('loopstart',0);loops(nloops)%start=views(nv)
      cond=as_condition(expr(1))
      if(axes(cond)>0)call fail('while condition must be scalar')
      call bounds(i,last,margin,beg,finish)
      call event('loopguard',cond)
      call block_parse(beg,finish,margin+4,tret)
      call end_loop()
      i=finish;ln=i;idx=len(line(i)%text)+1
      return
    end if
    cond=as_condition(expr(1))
    if(axes(cond)>0)call fail('if condition must be scalar')
    call bounds(i,last,margin,beg,finish)
    call event('branch',cond)
    call block_parse(beg,finish,margin+4,tret)
    left_n=nb
    allocate(left(left_n),left_name(left_n))
    left=binding(:nb);left_name=names(:nb)
    call rewind_locals(base);nb=base;binding(:base)=old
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
160 if(.not.haselse.and.tret>0.and.i<last.and.return_slot(level)==0)then
      ! A guard return followed by a fall-through body acts as an else.
      call event('otherwise',0)
      call block_parse(i+1,last,margin,fret)
      i=last
    end if
    call event('endbranch',0)
    if(return_slot(level)/=0.and.(tret/=0.or.fret/=0))then
      ! A returning branch exits the whole inline body. Only the surviving
      ! branch contributes bindings to code following this conditional.
      if(tret/=0.and.fret/=0)then
        ret=return_slot(level);call rewind_locals(base);nb=base;binding(:base)=old
      else if(fret/=0)then
        call rewind_locals(base)
        nb=left_n;binding(:nb)=left;names(:nb)=left_name
      end if
      ln=i;idx=len(line(i)%text)+1
      return
    end if
    if((tret==0).neqv.(fret==0))call fail('both if and else must return')
    right_n=nb
    allocate(right(right_n),right_name(right_n))
    right=binding(:nb);right_name=names(:nb)
    call rewind_locals(base);nb=base;binding(:base)=old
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
    ln=i;idx=len_trim(line(i)%text)+1
  end subroutine
