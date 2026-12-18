module parser
  use tree
  use iso_fortran_env,only:iostat_end,iostat_eor
  implicit none
  character(*),parameter::letters='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_',digits='0123456789'
  type fn
    character(63)::name='',args(16)=''
    integer::n=0,first=0,last=0,unit_id=1
    logical::busy=.false.
  end type
  type(fn)::functions(128)
  integer :: nlinks=0,links(1024)=0,linkowner(1024)=0
  integer :: modstate(64)=0,modfirst(64)=0,modlast(64)=0
  character(63)::modnames(64)=''
  integer::globals=0,nf=0,nb=0,scope=0,steps=0,level=0,depth=0
  character(63)::names(4096)
  integer::binding(4096)
contains
  include 'modules.inc'
  include 'statements.inc'
  subroutine ws()
    do while(idx<=len_trim(line(ln)))
      if(line(ln)(idx:idx)/=' ')exit
      idx=idx+1
    end do
  end subroutine
  character function next()
    call ws()
    next=' '
    if(idx<=linecap)next=line(ln)(idx:idx)
  end function
  logical function eat(c)
    character,intent(in)::c
    eat=next()==c
    if(eat)idx=idx+1
  end function
  subroutine need(c)
    character,intent(in)::c
    if(.not.eat(c))call fail('expected '//c)
  end subroutine
  function ident()result(id)
    character(:),allocatable::id
    integer::start
    if(index(letters,next())==0)call fail('expected name')
    start=idx
    do while(idx<=linecap)
      if(index(letters//digits,line(ln)(idx:idx))==0)exit
      idx=idx+1
    end do
    if(idx-start>63)call fail('identifier too long')
    id=line(ln)(start:idx-1)
  end function
  subroutine assign(id,k)
    character(*),intent(in)::id
    integer,intent(in)::k
    integer j
    do j=nb,scope+1,-1
      if(names(j)==id)then
        binding(j)=k;return
      end if
    end do
    if(nb>=size(names))call fail('symbol limit')
    nb=nb+1;names(nb)=id;binding(nb)=k
  end subroutine
  function number()result(k)
    integer::k,start,p,rc,n
    real(real64)::x
    logical::point,expo
    character c
    start=idx;p=0;point=.false.;expo=.false.;n=0
    do while(idx<=linecap)
      c=line(ln)(idx:idx)
      if(index(digits,c)>0)then
        n=n+1
      else if(c=='.'.and..not.point.and..not.expo)then
        point=.true.;p=4
      else if(index('eE',c)>0.and..not.expo.and.n>0)then
        expo=.true.;p=4;n=0
        if(idx<linecap)then
          if(index('+-',line(ln)(idx+1:idx+1))>0)idx=idx+1
        end if
      else
        exit
      end if
      idx=idx+1
    end do
    if(n==0)call fail('malformed numeric literal')
    read(line(ln)(start:idx-1),*,iostat=rc)x
    if(rc/=0)call fail('invalid number')
    if(p==4.and.abs(x)>huge(1.0))call fail('FP32 literal overflow')
    k=literal(x,p)
  end function
  logical function keyword(key)
    character(*),intent(in)::key
    integer after
    call ws()
    keyword=.false.;after=idx+len(key)
    if(after>linecap+1)return
    if(line(ln)(idx:after-1)/=key)return
    if(after<=linecap)then
      if(index(letters//digits,line(ln)(after:after))>0)return
    end if
    idx=after;keyword=.true.
  end function

  recursive integer function expr(minp,bp)result(k)
    integer,intent(in)::minp
    integer,optional,intent(in)::bp
    integer levelbp,zero,one,truth,lhs
    integer dyn,axis,loc,part,ct
    integer::a,b,j,m,args(maxarg),pr,off,t,sub(3),pwr,base
    character::c
    character(:),allocatable::id
    depth=depth+1
    if(depth>96)call fail('expression nesting limit')
    c=next()
    levelbp=1
    if(present(bp))levelbp=bp
    if(minp==1.and.levelbp<=3)then
      if(keyword('not'))then
        a=expr(1,3)
        if(v(a)%d(1)>0)call fail('not expects a scalar')
        zero=literal(0.0_real64,0)
        k=add(node(op='cmp==',a=a,b=zero,prec=4))
        goto 140
      end if
    end if
    if(eat('('))then
      k=expr(1);call need(')')
    else if(eat('-'))then
      a=expr(3);k=binary('*',literal(-1.0_real64,0),a)
    else if(index(digits//'.',c)>0)then
      k=number()
    else if(eat('['))then
      m=0;a=0;sub=0
      do
        b=expr(1);m=m+1
        if(m==1)sub=v(b)%d
        if(any(sub/=v(b)%d))call fail('ragged list')
        if(sub(3)>0)call fail('rank exceeds three')
        if(m>maxarg)call fail('list exceeds 64 items')
        a=add(node(op='item',a=a,b=b,prec=max(v(a)%prec,v(b)%prec,4)))
        if(eat(']'))exit
        call need(',')
      end do
      k=add(node(op='list',a=a,d=[m,sub(1),sub(2)],prec=v(a)%prec))
    else
      id=ident()
      if(eat('('))then
        args=0;m=0
        if(id=='csv'.or.id=='csv64')then
          k=csv_node(id)
          goto 120
        end if
        if(.not.eat(')'))then
          do
            if(m>=maxarg)call fail('too many arguments')
            m=m+1;args(m)=expr(1)
            if(eat(')'))exit
            call need(',')
          end do
        end if
        j=resolve(id,owner(ln))
        if(j>0)then
          k=invoke(j,args,m)
        else if(id=='arg'.or.id=='argc')then
          if(library)call fail('runtime arguments unavailable in library')
          if(id=='argc')then
            if(m/=0)call fail('argc takes no arguments')
            k=add(node(op='argc',prec=8))
          else
            if(m<1.or.m>2)call fail('expected arg(index[, default])')
            t=whole(args(1),.false.)
            if(v(args(2))%d(1)>0)call fail('default must be scalar')
            k=add(node(op='arg',a=args(2),prec=8,x=real(t,real64)))
          end if
        else
          k=builtin(id,args,m)
        end if
      else
        do j=nb,1,-1
          if(owner(ln)>1.and.j<=scope)cycle
          if(level>0.and.j>globals.and.j<=scope)cycle
          if(names(j)==id)exit
        end do
        if(j==0)call fail('undefined variable '//id)
        k=binding(j)
      end if
    end if
120 if(eat('['))then
      m=count(v(k)%d>0)
      if(m==0)call fail('cannot index scalar')
      off=0;dyn=0
      do j=1,m
        if(j>1)call need(',')
        a=expr(1)
        c=next()
        if(m==1.and.c==':')then
          call need(':')
          t=whole(a,.true.)
          a=expr(1);off=whole(a,.false.);call need(']')
          if(off<=t.or.off>v(k)%n)call fail('slice out of bounds or empty')
          k=add(node(op='slice',a=k,x=real(t,real64),d=[off-t,0,0],prec=v(k)%prec))
          goto 130
        end if
        axis=v(k)%d(j)
        if(v(a)%op=='const'.and.v(a)%prec==0)then
          t=whole(a,.true.)
          if(t>=axis)call fail('index out of bounds')
          part=a
        else
          if(library.or.v(a)%d(1)>0)call fail('runtime index requires a program scalar')
          part=add(node(op='index',a=a,prec=8,x=real(axis,real64)))
          if(dyn==0)dyn=literal(real(off,real64),0)
        end if
        if(dyn==0)then
          off=off*axis+t
        else
          ct=literal(real(axis,real64),0)
          loc=binary('*',dyn,ct)
          dyn=binary('+',loc,part)
        end if
      end do
      call need(']')
      k=add(node(op='at',a=k,b=dyn,x=real(off,real64),prec=v(k)%prec))
    end if
130 c=next()
    if(c=='*'.and.idx<linecap)then
      if(line(ln)(idx:idx+1)=='**')then
        idx=idx+2
        b=expr(3);pwr=whole(b,.false.)
        if(pwr>16)call fail('power must be between 1 and 16')
        base=k
        do j=2,pwr
          k=binary('*',k,base)
        end do
      end if
    end if
    do
      c=next()
      if(index('+-*/@',c)==0)exit
      pr=merge(1,2,index('+-',c)>0)
      if(pr<minp)exit
      idx=idx+1;b=expr(pr+1)
      if(c=='@')then
        args=0;args(1:2)=[k,b];k=builtin('matmul',args,2)
      else
        k=binary(c,k,b)
      end if
    end do
    if(minp==1.and.levelbp<=3)then
      c=next()
      if(index('=<>!',c)>0)then
        id=c;idx=idx+1
        if(idx<=linecap)then
          if(line(ln)(idx:idx)=='=')then
            id=id//'=';idx=idx+1
          end if
        end if
        if(id=='='.or.id=='!')call fail('expected == or !=')
        b=expr(1,4)
        sub=v(k)%d
        if(sub(1)==0)sub=v(b)%d
        if(v(b)%d(1)>0.and.any(sub/=v(b)%d))call fail('comparison shapes differ')
        if(id=='!=')id='/='
        k=add(node(op='cmp'//id,a=k,b=b,prec=max(4,v(k)%prec,v(b)%prec),d=sub))
      end if
    end if
140 if(minp==1.and.levelbp<=2)then
      do
        if(keyword('and'))then
          pr=2
        else if(levelbp==1)then
          if(.not.keyword('or'))exit
          pr=1
        else
          exit
        end if
        if(library)call fail('boolean control requires program mode')
        lhs=k
        if(v(lhs)%d(1)>0)call fail('boolean operand must be scalar')
        flow=.true.
        call event('branch',lhs)
        if(pr==1)call event('otherwise',0)
        b=expr(1,pr+1)
        if(v(b)%d(1)>0)call fail('boolean operand must be scalar')
        zero=literal(0.0_real64,0);one=literal(1.0_real64,0)
        truth=add(node(op='cmp/=',a=b,b=zero,prec=4))
        call event('endbranch',0)
        if(pr==2)then
          k=merged(lhs,truth,zero)
        else
          k=merged(lhs,one,truth)
        end if
      end do
    end if
    depth=depth-1
  end function
  recursive function invoke(j,args,m)result(k)
    integer,intent(in)::j,args(:),m
    integer::k,save_ln,save_idx,base,oldscope,i
    if(m/=functions(j)%n)call fail('wrong argument count')
    if(functions(j)%busy)call fail('recursive function')
    save_ln=ln;save_idx=idx;base=nb;oldscope=scope;scope=nb
    functions(j)%busy=.true.
    do i=1,m
      call assign(functions(j)%args(i),args(i))
    end do
    if(level==0)globals=base
    level=level+1
    call block_parse(functions(j)%first,functions(j)%last,4,k)
    level=level-1
    if(k==0)call fail('missing return')
    functions(j)%busy=.false.
    nb=base;scope=oldscope;ln=save_ln;idx=save_idx
  end function
  integer function indent(j)
    integer,intent(in)::j
    indent=verify(line(j),' ')-1
  end function
  recursive subroutine block_parse(first,last,margin,ret)
    integer,intent(in)::first,last,margin
    integer,intent(out)::ret
    integer::i,j,k,beg,finish,counted,tmp,it,step,initial
    character(:),allocatable::id,name
    if(margin>64)call fail('too many nested blocks')
    ret=0;i=first
    do while(i<=last)
      ln=i;idx=margin+1
      if(indent(i)<0)then
        i=i+1;cycle
      end if
      steps=steps+1
      if(steps>32768)call fail('expansion limit')
      if(indent(i)/=margin)call fail('expected '//str(margin)//' spaces')
      id=ident()
      if(owner(i)>1.and.margin==0.and.id/='def'.and.id/='from')call fail('modules contain only imports and def')
      select case(id)
      case('from')
        if(margin/=0)call fail('imports must be top level')
        call import_line()
      case('if','while')
        if(library)call fail('control flow requires program mode')
        call control(id,i,last,margin,ret)
        if(ret/=0)return
      case('assert')
        if(library)call fail('assert requires program mode')
        k=expr(1)
        call event('assertion',k)
      case('save_csv')
        if(library)call fail('save_csv requires program mode')
        call need('(');call save_node()
      case('def','for')
        name=ident()
        if(id=='def')then
          if(margin/=0.or.nf>=size(functions))call fail('invalid function definition')
          if(resolve(name,owner(i))/=0)call fail('duplicate function')
          nf=nf+1;functions(nf)%name=name;functions(nf)%unit_id=owner(i)
          call need('(')
          if(.not.eat(')'))then
            do
              j=functions(nf)%n+1
              if(j>16)call fail('at most 16 parameters')
              functions(nf)%args(j)=ident()
              if(any(functions(nf)%args(:j-1)==functions(nf)%args(j)))call fail('duplicate parameter')
              functions(nf)%n=j
              if(eat(')'))exit
              call need(',')
            end do
          end if
        else
          if(ident()/='in')call fail('expected in')
          if(ident()/='range')call fail('expected range')
          call range_spec(initial,counted,step)
        end if
        call bounds(i,last,margin,beg,finish)
        if(id=='def')then
          functions(nf)%first=beg;functions(nf)%last=finish
        else
          do it=initial,counted,step
            call assign(name,literal(real(it,real64),0))
            call block_parse(beg,finish,margin+4,tmp)
            if(tmp/=0)then
              ret=tmp;return
            end if
          end do
        end if
        i=finish
      case('return')
        if(level==0)call fail('return outside def')
        ret=expr(1)
        if(next()/=' ')call fail('unexpected text after return')
        return
      case('print','export')
        if(level/=0)call fail('output must be at top level')
        call need('(')
        if(id=='print')then
          if(library)call fail('use export in a kernel')
          call print_line()
        else
          k=expr(1);call need(')')
          if(.not.library.or.outid/=0)call fail('expected a single kernel export')
          outid=k
        end if
      case default
        call need('=');k=expr(1);call assign(id,k)
      end select
      if(next()/=' ')call fail('unexpected text')
      i=i+1
    end do
  end subroutine
  subroutine parse()
    integer j
    call read_unit(trim(filename),'<main>')
    call block_parse(1,modlast(1),0,j)
    if(library)then
      if(outid==0.or.nin==0)call fail('kernel needs input and export')
    else if(nv==0)then
      call fail('expected print, assert or save_csv')
    end if
  end subroutine
end module
