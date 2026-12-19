  integer function read_tensor_type(p)result(ty)
    integer,intent(out)::p
    integer r,q
    character(:),allocatable::name
    call need('[');name=ident()
    if(name/='f32'.and.name/='f64')call fail('tensor element type must be f32 or f64')
    p=merge(4,8,name=='f32')
    call need(',');call ws();q=number();r=whole(q,array_preview);call need(']')
    if(r>max_rank)call fail('rank exceeds FPP_MAX_RANK')
    ty=tensor_type(r,p)
  end function
  recursive integer function runtime_section(a)result(k)
    integer,intent(in)::a
    integer r,j,p,first,last,step,flags,sub,chain
    integer,allocatable::ids(:,:),mask(:)
    logical trailing
    r=axes(a);p=v(a)%prec
    if(r==0)call fail('rank-zero tensor has no subscript axes')
    allocate(ids(3,r),mask(r));ids=0;mask=0;trailing=.false.;sub=0
    do j=1,r
      flags=0;first=0;last=0;step=0
      if(.not.trailing)then
        if(next()/=':')then
          first=expr(1);call require_index(first)
        end if
        if(eat(':'))then
          flags=1
          if(index(':,]',next())==0)then
            last=expr(1);call require_index(last)
          end if
          if(eat(':'))then
            if(index(',]',next())==0)then
              step=expr(1);call require_index(step)
            end if
          end if
        end if
        if(eat(']'))then
          trailing=.true.
        else
          if(j==r)call fail('too many indices')
          call need(',')
        end if
      else
        flags=1
      end if
      if(flags/=0)then
        sub=sub+1
        if(first/=0)flags=flags+2
        if(last/=0)flags=flags+4
      end if
      mask(j)=flags
      if(first==0)first=literal(0.0_real64,0)
      if(last==0)last=literal(0.0_real64,0)
      if(step==0)step=literal(1.0_real64,0)
      ids(:,j)=[first,last,step]
    end do
    if(sub==0)then
      chain=items(ids(1,:))
      k=add(node(op='tensor_at',a=a,b=chain,prec=p))
    else
      chain=items(reshape(ids,[3*r]))
      k=add(node(op='tensor_slice',a=a,b=chain,ty=tensor_type(sub,p),prec=p,stride=mask))
    end if
  end function
  recursive subroutine store_tensor_element(a)
    integer,intent(in)::a
    integer j,k,b,key
    integer,allocatable::ids(:)
    allocate(ids(axes(a)))
    call need('[')
    do j=1,size(ids)
      if(j>1)call need(',')
      ids(j)=expr(1);call require_index(ids(j))
    end do
    call need(']');call need('=');b=expr(1)
    if(v(b)%ty/=0.or.axes(b)/=0)call fail('tensor element needs a real scalar')
    key=items(ids)
    k=add(node(op='item',a=key,b=b))
    call event('tensor_put',a,k)
  end subroutine
