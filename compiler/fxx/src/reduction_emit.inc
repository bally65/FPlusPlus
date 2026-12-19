  ! A scalar-broadcast map has no shape failure of its own. Its tensor
  ! operand already exists and was checked on allocation. Only inline a
  ! single-use, same-precision chain from this exact source statement.
  subroutine plan_reductions()
    integer i,k,j,next_value,a,b,level
    logical pure_gap
    fused_maps=0
    if(session.or.library)return
    do i=1,nn
      if(.not.v(i)%live.or.v(i)%op/='tensor_reduce')cycle
      if(text_of(i)%text/='sum'.and.text_of(i)%text/='mean')cycle
      k=v(i)%a;next_value=i
      ! A one-use contiguous f32 -> f64 widening cannot fail on a value.
      ! Keep the producer in storage. Widen only the element being added,
      ! preserving the selected accumulation order without a second tensor.
      if(v(k)%op=='tensor_unary'.and.v(k)%refs==1.and.v(k)%origin==v(i)%origin)then
        a=v(k)%a
        if(text_of(k)%text=='f64'.and.v(k)%prec==8.and.v(a)%prec==4.and.v(a)%material)then
          if(is_dynamic(a).and.k==i-1.and.v(i)%prec==8)then
            v(k)%material=.false.
            fused_maps=fused_maps+1
            cycle
          end if
        end if
      end if
      do level=1,6
        if(k<=0.or.k>=next_value)exit
        if(v(k)%op/='tensor_bin'.or.v(k)%refs/=2)exit
        if(v(k)%origin/=v(i)%origin.or.aux(k)/=0)exit
        if(len(text_of(k)%text)/=1)exit
        if(index('+-*',text_of(k)%text)==0)exit
        a=v(k)%a;b=v(k)%b
        if(v(a)%prec/=v(i)%prec.or.v(b)%prec/=v(i)%prec)exit
        if((axes(a)==0).eqv.(axes(b)==0))exit
        pure_gap=.true.
        do j=k+1,next_value-1
          if(v(j)%op=='const')cycle
          if(v(j)%op=='f32'.or.v(j)%op=='f64')then
            if(v(v(j)%a)%op=='const')cycle
          end if
          if(v(j)%op=='tensor_wrap'.and.axes(j)==0)cycle
          pure_gap=.false.
          exit
        end do
        if(.not.pure_gap)exit
        v(k)%material=.false.
        fused_maps=fused_maps+1
        next_value=k
        k=merge(a,b,axes(a)>0)
      end do
    end do
  end subroutine

  function mapped_term(a,ix,base)result(s)
    integer,intent(in)::a
    character(*),intent(in)::ix
    integer,intent(out)::base
    integer k,n,chain(6),left,right,m
    character(:),allocatable::s,op
    k=a;n=0
    if(v(a)%op=='tensor_unary'.and..not.v(a)%material)then
      base=v(a)%a
      s='real('//buffer_name(base)//'('//ix//'),8)'
      return
    end if
    do while(v(k)%op=='tensor_bin'.and..not.v(k)%material)
      n=n+1
      if(n>size(chain))call fail('internal map reduction depth')
      chain(n)=k
      k=merge(v(k)%a,v(k)%b,axes(v(k)%a)>0)
    end do
    base=k
    s=buffer_name(k)//'('//ix//')'
    do m=n,1,-1
      k=chain(m);left=v(k)%a;right=v(k)%b
      op=text_of(k)%text
      if(axes(left)==0)then
        s='('//buffer_name(left)//'(0)'//op//s//')'
      else
        s='('//s//op//buffer_name(right)//'(0))'
      end if
    end do
  end function

  subroutine emit_mapped_fold(i,a)
    integer,intent(in)::i,a
    integer base,width
    character(:),allocatable::s,z,bound,stride,lane,vec,p
    z=name(i);p=kindstr(i);width=max(1,aux(i))
    s=mapped_term(a,'i',base)
    bound='size('//buffer_name(base)//')'
    call put(z//'=0')
    if(width==1)then
      call put('do i=0,'//bound//'-1')
    else
      stride=str(width);lane=str(width-1)
      vec=mapped_term(a,'i:i+'//lane,base)
      call put('block')
      call put('real('//p//') :: partial(0:'//lane//')')
      call put('integer :: prefix_idx')
      call put('prefix_idx='//bound//'-mod('//bound//','//stride//')')
      call put('partial=0')
      call put('do i=0,prefix_idx-1,'//stride)
      call put('partial=partial+'//vec)
      call put('end do')
      call put('do i=0,'//lane)
      call put(z//'='//z//'+partial(i)')
      call put('end do')
      call put('do i=prefix_idx,'//bound//'-1')
    end if
    call put(z//'='//z//'+'//s)
    call put('end do')
    if(width/=1)call put('end block')
    if(text_of(i)%text=='mean')then
      if(array_preview)then
        call put('if('//bound//'==0)then')
        call set_empty_nan(i,z)
        call put('else')
      end if
      call put(z//'='//z//'/'//bound)
      if(array_preview)call put('end if')
    end if
  end subroutine

  subroutine set_empty_nan(i,z)
    integer,intent(in)::i
    character(*),intent(in)::z
    ! Materialize the quiet NaN in the destination kind, without narrowing.
    if(v(i)%prec==4)then
      call put(z//'=transfer(int(z''7fc00000'',4),0.0_4)')
    else
      call put(z//'=transfer(int(z''7ff8000000000000'',8),0.0_8)')
    end if
  end subroutine
