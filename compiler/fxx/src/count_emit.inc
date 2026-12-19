  ! Turn a scalar comparison and a single conditional i64 increment into
  ! a logical select. No speculative checked addition and no assumed bound
  ! on the number of iterations. Keep the comparison's numeric result too.
  logical function emit_checked_count(i)result(done)
    integer,intent(in) :: i
    integer counter,one,plus,joined
    character(:),allocatable :: pred,x,test,delta
    done=.false.
    if(i+5>nn.or.target/='cpu'.or.library.or.watchpoints.or.profiling.or.session)return
    if(index(v(i)%op,'cmp')/=1.or.axes(i)/=0.or.v(i)%ty/=0)return
    if(v(i+1)%op/='branch'.or.v(i+1)%a/=i.or.v(i+4)%op/='endbranch')return
    one=i+2;plus=i+3;joined=i+5
    if(v(one)%op/='const'.or.v(one)%prec/=0.or.v(one)%x/=1)return
    if(v(plus)%op/='iop'.or.aux(plus)/=1.or.v(plus)%b/=one.or.v(plus)%ty/=8)return
    counter=v(plus)%a
    if(counter<=0.or.counter>=i)return
    if(v(counter)%ty/=8.or.axes(counter)/=0.or..not.v(counter)%material)return
    if(v(joined)%op/='join'.or.aux(joined)/=i.or.v(joined)%ty/=8)return
    if(v(joined)%a/=plus.or.v(joined)%b/=counter)return
    if(.not.all(v(i:joined)%live).or..not.v(joined)%material.or..not.v(plus)%material)return
    if(any(destination(i:joined)/=0))return
    ln=v(i)%origin;idx=1
    eligible=.false.;nl=0;ops=0;map_h=0;map_w=0;period=0
    pred=formula(v(i)%a,i,'i')
    pred=pred//trim(v(i)%op(4:))//formula(v(i)%b,i,'i')
    x=name(counter);test='fpp_taken';delta='merge(1_8,0_8,'//test//')'
    call put('block')
    call put('logical :: '//test)
    call put(test//'='//pred)
    call put(name(i)//'=merge(1.0_'//kindstr(i)//',0.0_'//kindstr(i)//','//test//')')
    call put('if('//x//'==huge(0_8).and.'//test//')call fpp_error("integer overflow",'//location(plus)//')')
    call put(name(plus)//'='//x//'+'//delta)
    call put(name(joined)//'='//name(plus))
    call put('end block')
    count_last=joined
    done=.true.
  end function
