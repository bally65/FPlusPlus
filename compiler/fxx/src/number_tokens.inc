  ! Parse digits without passing through a floating-point intermediary.
  integer function direct_integer(width)result(k)
    integer,intent(in)::width
    integer start,saved,finish,io
    integer(16)x
    character(:),allocatable::token
    logical negative
    k=0;call ws();saved=idx
    negative=eat('-')
    if(.not.negative)then
      if(eat('+'))call ws()
    end if
    call ws();start=idx
    do while(idx<=len(line(ln)%text))
      if(index(digits,line(ln)%text(idx:idx))==0)exit
      idx=idx+1
    end do
    finish=idx-1
    if(finish<start)then
      idx=saved;return
    end if
    if(.not.eat(')'))then
      idx=saved;return
    end if
    token=line(ln)%text(start:finish)
    if(negative)token='-'//token
    read(token,*,iostat=io)x
    if(io/=0)call fail('integer overflow in decimal literal')
    k=integer_wide(x,width)
  end function
