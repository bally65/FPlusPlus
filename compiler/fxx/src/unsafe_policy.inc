  subroutine check_unsafe_tokens()
    ! The source line is already stripped of comments. Scan raw tokens
    ! as well as parsed statements so a skipped template has no exemption.
    character(:),allocatable::text
    character q
    integer pos,a,n,after
    text=line(ln)%text
    pos=1;n=len(text)
    do while(pos<=n)
      select case(text(pos:pos))
      case('"',"'")
        q=text(pos:pos)
        pos=pos+1
        do while(pos<=n)
          if(text(pos:pos)==q)then
            pos=pos+1
            if(pos>n)exit
            if(text(pos:pos)/=q)exit
          end if
          pos=pos+1
        end do
      case default
        if(.not.name_start(text(pos:pos)))then
          pos=pos+1
          cycle
        end if
        a=pos
        do while(pos<=n)
          if(.not.name_part(text(pos:pos)))exit
          pos=pos+1
        end do
        select case(text(a:pos-1))
        case("unsafe")
          if(len_trim(text(:a-1))>0)cycle
        case("unsafe_bytes")
          after=pos
          do while(after<=n)
            if(text(after:after)/=' ')exit
            after=after+1
          end do
          if(after>n)cycle
          if(text(after:after)/='(')cycle
        case default
          cycle
        end select
        idx=a
        if(.not.deny_unsafe)call fail("borrow check rejects raw native access",1604)
        call fail("unsafe operation blocked by --deny-unsafe",1404)
      end select
    end do
  end subroutine
