  recursive integer function text_index(a)result(k)
    integer,intent(in)::a
    integer first,last,step,flags,items,i,ids(3)
    first=0;last=0;step=0;flags=0
    if(next()/=':')first=expr(1)
    if(.not.eat(':'))then
      call need(']');call require_index(first)
      k=add(node(op='text_at',a=a,b=first,prec=8,ty=merge(8,text_kind,v(a)%ty==bytes_kind)))
      return
    end if
    if(index(':]',next())==0)last=expr(1)
    if(eat(':'))then
      if(next()/=']')step=expr(1)
    end if
    call need(']')
    if(first/=0)flags=flags+1
    if(last/=0)flags=flags+2
    if(first==0)first=literal(0.0_real64,0)
    if(last==0)last=literal(0.0_real64,0)
    if(step==0)step=literal(1.0_real64,0)
    ids=[first,last,step];items=0
    do i=1,3
      call require_index(ids(i))
      items=add(node(op='item',a=items,b=ids(i)))
    end do
    k=add(node(op='text_slice',a=a,b=items,ty=v(a)%ty,prec=8))
    aux(k)=flags
  end function
  recursive subroutine write_file(op)
    character(*),intent(in)::op
    integer a,b
    call need('(');a=expr(1);call need(',');b=expr(1);call need(')')
    if(v(a)%ty/=text_kind)call fail('file path must be str')
    if(op=='write_text'.and.v(b)%ty/=text_kind)call fail('write_text needs str')
    if(op=='write_bytes'.and.v(b)%ty/=bytes_kind)call fail('write_bytes needs bytes')
    call event('writefile',a,b)
  end subroutine
