! Stable-version resolver. The project is node 0. Each decision adds a
! required package. On conflict we undo that choice and its transitive closure.
module fpp_resolve
  use fpp_archive
  implicit none
  type(package),allocatable :: catalog(:)
  integer,allocatable :: order(:),selected(:),visiting(:),work(:)
  integer :: count_selected=0,decisions=0,max_decisions=200000,max_packages=2048
  character(:),allocatable :: conflict
contains
  subroutine set_limit(name,value,upper)
    character(*),intent(in)::name
    integer,intent(inout)::value
    integer,intent(in)::upper
    character(32) text
    integer rc
    call get_environment_variable(name,text,status=rc)
    if(rc==1)return
    if(rc/=0.or.len_trim(text)<1.or.verify(trim(text),digits)/=0)call reject('bad '//name)
    read(text,*,iostat=rc)value
    if(rc/=0.or.value<1.or.value>upper)call reject('bad '//name)
  end subroutine

  logical function before(i,j)result(ok)
    integer,intent(in)::i,j
    if(catalog(i)%name==catalog(j)%name)then
      ok=compare(catalog(i)%version,catalog(j)%version)>0
    else
      ok=catalog(i)%name<catalog(j)%name
    end if
  end function

  recursive subroutine sort_indices(lo,hi)
    integer,intent(in)::lo,hi
    integer mid,i,j,k
    logical left
    if(lo>=hi)return
    mid=(lo+hi)/2
    call sort_indices(lo,mid);call sort_indices(mid+1,hi)
    i=lo;j=mid+1
    do k=lo,hi
      left=j>hi
      if(i<=mid.and.j<=hi)left=before(order(i),order(j))
      if(left)then
        work(k)=order(i);i=i+1
      else
        work(k)=order(j);j=j+1
      end if
    end do
    order(lo:hi)=work(lo:hi)
  end subroutine

  integer function active(id)result(node)
    character(*),intent(in)::id
    integer i
    node=-1
    do i=0,count_selected
      if(catalog(selected(i))%name==id)then
        node=selected(i)
        return
      end if
    end do
  end function

  logical function allowed(index)result(ok)
    integer,intent(in)::index
    integer j,k
    ok=.false.
    do j=0,count_selected
      associate(prev=>catalog(selected(j)),p=>catalog(index))
        do k=1,size(prev%requires)
          if(prev%requires(k)%name/=p%name)cycle
          if(.not.accepts(p%version,prev%requires(k)%range))return
        end do
        do k=1,size(p%modules)
          if(any(prev%modules==p%modules(k)))then
            conflict='module '//trim(p%modules(k))//' belongs to both '//trim(prev%name)//' and '//trim(p%name)
            return
          end if
        end do
      end associate
    end do
    ok=.true.
  end function

  recursive logical function cyclic(node)result(blocked)
    integer,intent(in)::node
    integer j,next
    blocked=visiting(node)==1
    if(blocked)then
      conflict='dependency cycle via '//trim(catalog(node)%name)
      return
    end if
    if(visiting(node)==2)return
    visiting(node)=1
    do j=1,size(catalog(node)%requires)
      next=active(catalog(node)%requires(j)%name)
      if(next<0)cycle
      if(cyclic(next))then
        blocked=.true.
        return
      end if
    end do
    visiting(node)=2
  end function

  recursive logical function solve()result(found)
    character(name_len) needed
    integer j,k,q,idx,target
    found=.false.;needed=''
    do j=0,count_selected
      idx=selected(j)
      do k=1,size(catalog(idx)%requires)
        associate(r=>catalog(idx)%requires(k))
          target=active(r%name)
          if(target<0)then
            if(needed==''.or.r%name<needed)needed=r%name
          else if(.not.accepts(catalog(target)%version,r%range))then
            conflict=trim(catalog(idx)%name)//' requires '//trim(r%name)//' '//trim(r%range)// &
                     ' but selected '//catalog(target)%tag
            return
          end if
        end associate
      end do
    end do
    if(needed=='')then
      visiting=0
      found=.not.cyclic(0)
      return
    end if
    if(count_selected>=max_packages)call reject('FPP_MAX_PACKAGES exceeded')
    conflict='no compatible release of '//trim(needed)
    do q=1,size(order)
      idx=order(q)
      if(catalog(idx)%name<needed)cycle
      if(catalog(idx)%name>needed)exit
      decisions=decisions+1
      if(decisions>max_decisions)call reject('FPP_MAX_CHOICES exceeded')
      if(.not.allowed(idx))cycle
      count_selected=count_selected+1
      selected(count_selected)=idx
      if(solve())then
        found=.true.
        return
      end if
      count_selected=count_selected-1
    end do
  end function

  subroutine resolve_graph()
    integer i,a,b,n
    n=ubound(catalog,1)
    call set_limit('FPP_MAX_PACKAGES',max_packages,8192)
    call set_limit('FPP_MAX_CHOICES',max_decisions,100000000)
    allocate(order(n),work(n),visiting(0:n),selected(0:n))
    order=[(i,i=1,n)]
    call sort_indices(1,n)
    do i=2,n
      a=order(i-1);b=order(i)
      if(catalog(a)%name==catalog(b)%name.and.catalog(a)%tag==catalog(b)%tag) &
        call reject('duplicate release '//trim(catalog(b)%name)//' '//catalog(b)%tag)
    end do
    selected(0)=0;count_selected=0;decisions=0
    conflict='unsatisfied requirements'
    if(.not.solve())call reject('resolution failed, '//conflict)
    ! Use canonical package order, independent of registry enumeration order.
    k_order: block
      integer k,j
      visiting=0
      do j=1,count_selected
        visiting(selected(j))=1
      end do
      k=0
      do j=1,n
        if(visiting(order(j))==0)cycle
        k=k+1;selected(k)=order(j)
      end do
    end block k_order
  end subroutine

  function lock_text() result(text)
    character(:),allocatable::text
    integer j
    text='FPP-LOCK 1'//nl//'manifest '//catalog(0)%digest//nl
    do j=1,count_selected
      associate(p=>catalog(selected(j)))
        text=text//'use '//trim(p%name)//' '//trim(p%tag)//' '//p%digest//nl
      end associate
    end do
  end function
end module
