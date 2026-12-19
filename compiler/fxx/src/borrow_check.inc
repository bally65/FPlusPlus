  ! Only declarations in the compiler-supplied modules carry native authority.
  ! A local record named Buffer or a helper named release_buffer gets none.
  logical function trusted_storage_unit(u)result(trusted)
    integer,intent(in) :: u
    character(1024) lib
    integer rc
    trusted=.false.
    if(u<2.or.u>nfiles)return
    select case(modnames(u))
    case('memory','system_status','threads')
      call get_environment_variable('FPLUS_STDLIB',lib,status=rc)
      if(rc/=0.or.len_trim(lib)==0)return
      trusted=trim(files(u))==trim(lib)//'/'//trim(modnames(u))//'.fplus'
    end select
  end function

  subroutine borrow_error(i,message,code)
    integer,intent(in) :: i,code
    character(*),intent(in) :: message
    if(i>0.and.i<=nn)then
      ln=v(i)%origin
      if(ln>0.and.ln<=ns)idx=max(1,verify(line(ln)%text,' '))
    end if
    call fail(message,code)
  end subroutine

  subroutine check_borrowed_storage()
    integer,parameter :: buffer=1,view=2,matrix=3,aggregate=4
    integer,parameter :: local=1,formal=2,guarded=3,released=4
    integer,allocatable :: category(:),kind(:),root(:),state(:),scope_at(:),opens(:)
    integer,allocatable :: loan(:),last_use(:),parent(:),next_loan(:),active(:)
    integer(int64),allocatable :: offset_of(:),bound(:)
    integer :: j,h,k,u,t,rc,saved_ln,saved_idx,mem,credit
    logical,allocatable :: trusted(:)
    saved_ln=ln;saved_idx=idx
    allocate(trusted(nfiles),category(0:nrecords),stat=rc)
    if(rc/=0)call fail('borrow type table exceeds memory budget',1506)
    mem=0
    do u=1,nfiles
      trusted(u)=trusted_storage_unit(u)
      if(trusted(u).and.modnames(u)=='memory')mem=u
    end do
    ! Raw native declarations were rejected at the module boundary.
    if(.not.any(trusted))return
    category=0
    do j=1,nf
      k=functions(j)%record_id
      if(k==0.or.functions(j)%unit_id/=mem)cycle
      select case(functions(j)%name)
      case('Buffer');category(k)=buffer
      case('View');category(k)=view
      case('MatrixStorage');category(k)=matrix
      end select
    end do
    ! Records can refer only to earlier declarations. Only Result[T] is
    ! transparent. Ordinary aggregates cannot hide storage or a bound view.
    do j=1,nrecords
      if(category(j)/=0)cycle
      do k=1,records(j)%n
        t=record_key-records(j)%ty(k)
        if(t<1.or.t>=j)cycle
        if(category(t)==0)cycle
        category(j)=merge(category(t),aggregate,records(j)%is_result)
      end do
    end do
    allocate(kind(0:nn),root(0:nn),state(0:nn),scope_at(0:nn),bound(0:nn),opens(0:nn),stat=rc)
    if(rc/=0)call fail('borrow analysis exceeds memory budget',1506)
    kind=0;root=0;state=0;scope_at=0;bound=-1;opens=0
    do j=1,nn
      t=record_key-v(j)%ty
      if(t>0.and.t<=nrecords)kind(j)=category(t)
    end do
    allocate(loan(0:nn),last_use(0:nn),offset_of(0:nn),parent(0:nn),next_loan(0:nn),active(0:nn),stat=rc)
    if(rc/=0)call fail('loan liveness exceeds memory budget',1506)
    loan=0;last_use=0;offset_of=-1;parent=0;next_loan=0;active=0
    credit=max_steps
    call view_liveness()
    do h=1,nproc
      u=owner(procs(h)%header)
      if(trusted(u))cycle
      if(procs(h)%foreign.or.procs(h)%exposed)call borrow_error(procs(h)%first,'untrusted native interface',1504)
      call inspect_region(procs(h)%first,procs(h)%last)
    end do
    call inspect_region(1,main_end)
    ln=saved_ln;idx=saved_idx
  contains

    subroutine view_liveness()
      ! Direct use extends through the enclosing call, not just through
      ! evaluation of that argument. Account for back-edges conservatively.
      integer,allocatable :: loop_end(:)
      integer i,a,b,k,d,source,outer,left,right,mid
      allocate(loop_end(0:nn),source=0)
      do i=1,nn
        if(v(i)%op=='loopend')loop_end(aux(i))=i
      end do
      d=0
      do i=1,nn
        a=v(i)%a;b=v(i)%b
        if(loop_end(i)>0)then
          d=d+1;opens(d)=i
        end if
        if(kind(i)==view)then
          select case(v(i)%op)
          case('formal','call')
            loan(i)=i
          case('member','try_value','result_ok','copy')
            loan(i)=loan(a)
          end select
        end if
        do k=1,2
          source=merge(a,b,k==1)
          if(source<=0.or.source>nn)cycle
          outer=loan(source)
          if(outer==0)cycle
          last_use(outer)=max(last_use(outer),i)
          ! Find the outermost enclosing loop entered after acquisition.
          ! Iterations of that loop can observe the same loan again.
          left=1;right=d+1
          do while(left<right)
            mid=(left+right)/2
            if(opens(mid)>outer)then
              right=mid
            else
              left=mid+1
            end if
          end do
          if(left<=d)last_use(outer)=max(last_use(outer),loop_end(opens(left)))
        end do
        select case(v(i)%op)
        case('call','deferred','invoke_fn')
          k=merge(b,a,v(i)%op=='invoke_fn')
          do while(k>0)
            outer=loan(v(k)%b)
            if(outer>0)last_use(outer)=max(last_use(outer),i)
            k=v(k)%a
          end do
        case('loopend')
          d=d-1
        end select
      end do
      opens=0
    end subroutine

    logical function ancestor(candidate,id)result(found)
      integer,intent(in) :: candidate,id
      integer k
      found=.false.;k=id
      do while(k>0)
        if(k==candidate)then
          found=.true.;return
        end if
        k=parent(k)
      end do
    end function

    logical function apart(x,y)result(yes)
      integer,intent(in) :: x,y
      yes=.true.
      if(bound(x)==0.or.bound(y)==0)return
      yes=.false.
      if(min(bound(x),bound(y),offset_of(x),offset_of(y))<0)return
      yes=bound(x)<=offset_of(y)-offset_of(x).or.bound(y)<=offset_of(x)-offset_of(y)
    end function

    subroutine examine_loans(id,at,creating)
      ! A view is writable. Require exclusive live ranges. A subview
      ! temporarily suspends its ancestors, which can be used again later.
      integer,intent(in) :: id,at
      logical,intent(in) :: creating
      integer r,q,keep,nxt,current
      r=root(id);q=active(r);keep=0;current=loan(id)
      do while(q>0)
        credit=credit-1
        if(credit<0)call borrow_error(at,'borrow analysis work limit (FPP_MAX_STEPS)',1506)
        nxt=next_loan(q)
        if(last_use(q)>=at)then
          if(.not.ancestor(q,current).and..not.apart(q,id)) &
            call borrow_error(at,'writable views may overlap, end the previous borrow or prove disjoint ranges',1508)
          next_loan(q)=keep;keep=q
        end if
        q=nxt
      end do
      if(creating.and.last_use(id)>at)then
        next_loan(id)=keep;keep=id
      end if
      active(r)=keep
    end subroutine

    subroutine ensure_live(id,at)
      integer,intent(in) :: id,at
      integer r
      if(id==0.or.kind(id)==0)return
      r=root(id)
      if(r==0)call borrow_error(at,'cannot prove the origin of this storage value',1506)
      if(state(r)==released)call borrow_error(at,'storage used after release or transfer',1502)
    end subroutine

    integer(int64) function extent(id)result(n)
      integer,intent(in) :: id
      n=-1
      if(v(id)%op/='iconst')return
      if(v(id)%ival<0)then
        n=-2
      else if(v(id)%ival<=huge(n))then
        n=int(v(id)%ival,int64)
      end if
    end function

    subroutine inspect_region(first,last)
      integer,intent(in) :: first,last
      integer i,a,b,r,q,d,live_count,proc_id,unit_id,k,n,j,pending,base
      integer(int64) length,offset
      integer,allocatable :: argv(:)
      character(symbol_width) :: callee
      logical native_memory,drop,late
      allocate(argv(max_params))
      live_count=0;d=0;opens(0)=0
      do i=first,last
        a=v(i)%a;b=v(i)%b
        if(kind(i)==aggregate)call borrow_error(i,'storage cannot be captured in a record or closure',1501)
        select case(v(i)%op)
        case('formal')
          if(kind(i)>0)then
            root(i)=i;state(i)=formal
            if(kind(i)==view)offset_of(i)=0
          end if
        case('nresult','result_err','unused','item')
          cycle
        case('construct')
          if(kind(i)>0)call borrow_error(i,'use checked allocation or borrowing instead of a storage constructor',1504)
        case('native_bytes')
          call borrow_error(i,'raw pointer access is outside the borrow profile',1504)
        case('cleanup')
          proc_id=aux(a)
          if(owner(procs(proc_id)%header)==mem.and.procs(proc_id)%name=='release_buffer')then
            r=root(v(v(a)%a)%b)
            if(r==0.or.state(r)/=guarded)call borrow_error(i,'unbalanced lexical cleanup',1503)
            state(r)=released
          end if
        case('branch','loopstart','rangestart')
          d=d+1;opens(d)=live_count
        case('loopguard','otherwise','endbranch','loopend')
          if(d<=0)call borrow_error(i,'unbalanced control flow in borrow checker',1506)
          if(live_count/=opens(d))call borrow_error(i,'a control-flow path leaves an owner without cleanup',1505)
          if(v(i)%op=='endbranch'.or.v(i)%op=='loopend')d=d-1
        case('break','continue')
          ! A transfer may skip a lexical release in an enclosing block.
          if(live_count/=0)call borrow_error(i,'protect owners before transferring loop control',1505)
        case('fnvalue')
          if(kind(a)>0)call borrow_error(i,'a borrowed value cannot be captured',1509)
          if(trusted(owner(procs(aux(i))%header)))call borrow_error(i,'native wrappers require direct calls',1504)
        case('invoke_fn')
          if(kind(i)>0)call borrow_error(i,'cannot prove the ownership of an indirect result',1506)
          k=b
          do while(k>0)
            if(kind(v(k)%b)>0)call borrow_error(i,'cannot pass storage to an indirect call',1509)
            k=v(k)%a
          end do
        case('call','deferred')
          proc_id=aux(i);unit_id=owner(procs(proc_id)%header)
          native_memory=unit_id==mem
          callee=procs(proc_id)%name
          drop=native_memory.and.callee=='release_buffer'
          late=v(i)%op=='deferred'
          if(procs(proc_id)%foreign)then
            if(.not.trusted(unit_id).or..not.any(callee==[character(9)::'clock_ns','counter','cancelled'])) &
              call borrow_error(i,'raw runtime calls are outside the borrow profile',1504)
          end if
          n=procs(proc_id)%argc;k=a
          do j=n,1,-1
            argv(j)=v(k)%b;k=v(k)%a
          end do
          do j=1,n
            q=argv(j)
            if(kind(q)==0)cycle
            if(.not.drop)call ensure_live(q,i)
            if(.not.drop.and..not.(native_memory.and.(callee=='borrow'.or.callee=='subview')))then
              call examine_loans(q,i,.false.)
              do base=1,j-1
                if(root(argv(base))/=root(q))cycle
                if(loan(argv(base))==0.or.loan(q)==0.or..not.apart(argv(base),q)) &
                  call borrow_error(i,'the same writable storage cannot alias two parameters',1508)
              end do
            end if
            if(late.and..not.drop)call borrow_error(i,'deferred calls may only consume a local owner',1509)
            if(trusted(unit_id).and..not.native_memory)call borrow_error(i,'storage cannot cross a task boundary',1509)
          end do
          if(drop)then
            r=root(argv(1))
            if(r==0.or.state(r)/=local)call borrow_error(i,'release requires a unique, unguarded local owner',1503)
            if(scope_at(r)/=d)call borrow_error(i,'conditional release of an outer owner is not proven',1506)
            state(r)=merge(guarded,released,late)
            live_count=live_count-1
          else if(kind(i)==buffer.or.kind(i)==matrix)then
            if(late)call borrow_error(i,'deferred allocation would discard ownership',1505)
            if(native_memory.and.callee/='allocate_buffer'.and.callee/='allocate_matrix') &
              call borrow_error(i,'unexpected owner origin',1506)
            root(i)=i;state(i)=local;scope_at(i)=d;live_count=live_count+1
            if(native_memory.and.callee=='allocate_buffer')bound(i)=extent(argv(1))
          else if(kind(i)==view)then
            if(.not.native_memory.or.(callee/='borrow'.and.callee/='subview')) &
              call borrow_error(i,'a view cannot leave its checked scope',1501)
            base=argv(1);root(i)=root(base)
            offset=extent(argv(2));length=extent(argv(3))
            if(offset==-2.or.length==-2)call borrow_error(i,'negative borrow offset or length',1507)
            if(bound(base)>=0)then
              if(offset>bound(base).or.length>bound(base))call borrow_error(i,'borrow exceeds parent bounds',1507)
              if(offset>=0.and.length>bound(base)-offset)call borrow_error(i,'borrow exceeds parent bounds',1507)
            end if
            bound(i)=length;parent(i)=loan(base)
            if(offset>=0)then
              if(parent(i)==0)then
                offset_of(i)=offset
              else if(offset_of(base)>=0.and.offset_of(base)<=huge(offset)-offset)then
                offset_of(i)=offset_of(base)+offset
              end if
            end if
            call examine_loans(i,i,.true.)
          end if
        case('member','try_value','result_ok','copy')
          if(v(i)%op=='try_value')then
            ! On failure a fresh allocation has no payload. Every earlier
            ! live owner must already have a cleanup on the error path.
            pending=live_count
            if(root(a)==a.and.state(a)==local.and.v(a)%op=='call')pending=pending-1
            if(pending/=0)call borrow_error(i,'try may exit before release, register a defer first',1505)
          end if
          if(kind(a)>0)call ensure_live(a,i)
          if(v(i)%op=='member'.and.kind(a)>0.and..not.is_result_node(a))then
            if(kind(a)==buffer.and.aux(i)==1)call borrow_error(i,'raw storage handles cannot be extracted or sent',1504)
            if(kind(a)==view.and.aux(i)==1)call borrow_error(i,'a view cannot recover its owner',1504)
          end if
          if(kind(i)>0)then
            root(i)=root(a);bound(i)=bound(a);offset_of(i)=offset_of(a)
            if(root(i)==0)call borrow_error(i,'cannot identify resource origin',1506)
          end if
        case('setret')
          if(aux(i)/=0)then
            if(kind(a)>0)call borrow_error(i,'storage cannot cross an untyped return boundary',1501)
            cycle
          end if
          if(kind(a)>0.and.v(a)%op/='result_err')then
            if(kind(a)==view)call borrow_error(i,'a borrowed View cannot escape its owner',1501)
            call ensure_live(a,i)
            r=root(a)
            if(state(r)/=local.or.scope_at(r)/=d)call borrow_error(i,'cannot return a borrowed or deferred owner',1501)
            state(r)=released;live_count=live_count-1
          end if
          if(live_count/=0)call borrow_error(i,'return leaves a local owner without cleanup',1505)
        case default
          if(kind(i)>0)call borrow_error(i,'cannot prove storage provenance through this expression',1506)
        end select
      end do
      if(live_count/=0)call borrow_error(last,'missing release or ownership transfer',1505)
      if(d/=0)call borrow_error(last,'unbalanced storage scope',1506)
    end subroutine
  end subroutine
