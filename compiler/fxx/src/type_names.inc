  recursive function language_type(ty,precision)result(s)
    integer,intent(in)::ty,precision
    integer h,k,g,e
    character(:),allocatable::s,entry
    if(ty>16)then
      s='u'//str(8*(ty-16))
    else if(ty>0)then
      s='i'//str(8*ty)
    else if(ty==0)then
      s='f'//str(8*precision)
      if(precision==0)s='literal'
    else if(ty==ptr_kind)then
      s="ptr"
    else if(ty==text_kind)then
      s='str'
    else if(ty==bytes_kind)then
      s='bytes'
    else if(ty<=tensor_key)then
      s='tensor[f'//str(8*precision)//','//str((tensor_key-ty)/2)//']'
    else if(ty<record_key)then
      h=record_key-ty;s=trim(records(h)%name)
      if(records(h)%is_result)then
        s='Result['//language_type(records(h)%ty(3),records(h)%prec(3))//']'
      else if(records(h)%callable)then
        s=s//'['
        do k=1,ubound(records(h)%arg_ty,1)
          entry=language_type(records(h)%arg_ty(k),records(h)%arg_prec(k))
          s=s//entry//','
        end do
        s=s//language_type(records(h)%arg_ty(0),records(h)%arg_prec(0))//']'
      end if
    else if(ty==-30)then
      s='set[str]'
    else
      g=(-ty)/10;e=mod(-ty,10)
      if(ty< -30)then
        g=1+(-ty-31)/4;e=9+mod(-ty-31,4)
      end if
      entry=language_type(elem_type(e),elem_prec(e))
      s='list['//entry//']'
      if(g==2)s='dict[str,'//entry//']'
    end if
  end function
  function expression_type(k)result(s)
    integer,intent(in)::k
    integer j
    character(:),allocatable::s
    s=language_type(v(k)%ty,v(k)%prec)
    if(is_dynamic(k).or.axes(k)==0)return
    s=s//'['
    do j=1,axes(k)
      if(j>1)s=s//','
      s=s//str(v(k)%d(j))
    end do
    s=s//']'
  end function
  subroutine inspect_cell()
    integer j
    if(inspect_mode==1)then
      do j=1,size(prev_frame%ids)
        write(*,'(a)')trim(prev_frame%names(j))//'  '//expression_type(prev_frame%ids(j))
      end do
      if(size(prev_frame%ids)==0)write(*,'(a)')'(empty)'
    else
      do j=1,size(next_frame%ids)
        if(next_frame%names(j)=='fpp_inspect_expression')then
          write(*,'(a)')expression_type(next_frame%ids(j))
          return
        end if
      end do
      call fail('missing type query')
    end if
  end subroutine
