  function affine_index(ix,d,strides)result(s)
    ! Map a row-major flat position without materializing a tensor of indices.
    character(*),intent(in)::ix
    integer,intent(in)::d(:),strides(:)
    character(:),allocatable::s,term
    integer j,h
    h=1;s='0'
    do j=size(d),1,-1
      if(d(j)>1.and.strides(j)/=0)then
        term='('//ix//')'
        if(h/=1)term='('//term//'/'//str(h)//')'
        if(j>1)term='mod('//term//','//str(d(j))//')'
        if(strides(j)/=1)term=term//'*('//str(strides(j))//')'
        s=s//'+'//term
      end if
      h=h*d(j)
    end do
    s='('//s//')'
  end function
  function broadcast_index(ix,output,input)result(s)
    character(*),intent(in)::ix
    integer,intent(in)::output(:),input(:)
    character(:),allocatable::s
    integer j,h,n
    integer strides(size(output))
    if(size(input)==0)then
      s='0';return
    end if
    if(same_shape(output,input))then
      s=ix;return
    end if
    n=size(output)-size(input)
    if(n<0)call fail('internal broadcast rank')
    strides=0;h=1
    do j=size(input),1,-1
      if(input(j)>1)strides(n+j)=h
      h=h*input(j)
    end do
    s=affine_index(ix,output,strides)
  end function
  subroutine batch_mat(i)
    integer,intent(in)::i
    integer a,b,m,k,n,ra,rb,naxes,nbatches,cut
    character(:),allocatable::x,y,z,mm,kk,nnn
    a=v(i)%a;b=v(i)%b;ra=count(v(a)%d>0);rb=count(v(b)%d>0)
    m=1;n=1;k=v(a)%d(ra)
    if(ra>=2)m=v(a)%d(ra-1)
    if(rb>=2)n=v(b)%d(rb)
    naxes=max(0,ra-2,rb-2);nbatches=v(i)%n/(m*n)
    x=name(a);y=name(b);z=name(i);mm=str(m);kk=str(k);nnn=str(n);cut=n-mod(n,16)
    call put('block')
    call put('integer :: bt,ia,ib,ic')
    call put('real('//kindstr(i)//') :: acc(0:15),tmp')
    call put('do bt=0,'//str(nbatches-1))
    call put('ia='//broadcast_index('bt',v(i)%d(:naxes),v(a)%d(:max(0,ra-2)))//'*'//str(m*k))
    call put('ib='//broadcast_index('bt',v(i)%d(:naxes),v(b)%d(:max(0,rb-2)))//'*'//str(k*n))
    call put('ic=bt*'//str(m*n))
    call put('do r=0,'//mm//'-1')
    if(cut>0)then
      call put('do j=0,'//str(cut-16)//',16')
      call put('acc=0')
      call put('do l=0,'//kk//'-1')
      call put('acc=acc+'//x//'(ia+r*'//kk//'+l)*'//y//'(ib+l*'//nnn//'+j:ib+l*'//nnn//'+j+15)')
      call put('end do')
      call put(z//'(ic+r*'//nnn//'+j:ic+r*'//nnn//'+j+15)=acc')
      call put('end do')
    end if
    if(n>cut)then
      call put('do j='//str(cut)//','//nnn//'-1')
      call put('tmp=0')
      call put('do l=0,'//kk//'-1')
      call put('tmp=tmp+'//x//'(ia+r*'//kk//'+l)*'//y//'(ib+l*'//nnn//'+j)')
      call put('end do')
      call put(z//'(ic+r*'//nnn//'+j)=tmp')
      call put('end do')
    end if
    call put('end do')
    call put('end do')
    call put('end block')
  end subroutine

  logical function repeated_suffix(i)result(ok)
    integer,intent(in)::i
    integer a,r,s,j,t
    a=v(i)%a;r=count(v(i)%d>0);s=count(v(a)%d>0)
    ok=.true.
    do j=1,s
      if(v(a)%d(j)>1)exit
    end do
    if(j>s)return
    t=r-s+j
    ok=all(v(a)%d(j:s)==v(i)%d(t:r))
  end function
  recursive subroutine tile_plan(i,root)
    ! A single-use permutation is consumed at its destination coordinates.
    ! Repeated suffix broadcasts use one fixed-width inner loop instead of
    ! an elementwise modulo. Other maps retain the general strided path.
    integer,intent(in)::i,root
    integer j,r
    if(i==0)return
    if(i/=root.and.v(i)%material)return
    if(v(i)%op=='transpose')then
      j=v(i)%a;r=count(v(j)%d>0)
      map_h=v(j)%d(r-1);map_w=v(j)%d(r)
      return
    else if(v(i)%op=='broadcast')then
      if(repeated_suffix(i).and.v(v(i)%a)%n>1)period=max(period,v(v(i)%a)%n)
      return
    end if
    call tile_plan(v(i)%a,root);call tile_plan(v(i)%b,root)
  end subroutine
  function transposed_index(i,ix)result(s)
    integer,intent(in)::i
    character(*),intent(in)::ix
    character(:),allocatable::s,plane
    integer r,h,w
    r=count(v(i)%d>0);h=v(i)%d(r);w=v(i)%d(r-1)
    if(map_h==h.and.map_w==w)then
      s='l+i*'//str(w)//'+j'
    else
      plane=str(h*w)
      s='(('//ix//')/'//plane//')*'//plane//'+mod('//ix//','//str(h)//')*'//str(w)// &
        '+mod(('//ix//')/'//str(h)//','//str(w)//')'
    end if
  end function
  subroutine emit_map(i,z)
    integer,intent(in)::i
    character(*),intent(in)::z
    character(:),allocatable::s,ix
    ix='i'
    if(v(i)%d(1)>0)then
      call tile_plan(i,i)
      if(period>1)ix='l+j'
      if(map_h>0)ix='l+j*'//str(map_h)//'+i'
    end if
    s=formula(i,i,ix)
    if(len(s)>3600)call fail('fused expression too wide')
    if(v(i)%d(1)==0)then
      call put(z//'='//s)
    else if(map_h>0)then
      call put('do l=0,'//str(v(i)%n-1)//','//str(map_h*map_w))
      call put('do j=0,'//str(map_w-1))
      call put('do i=0,'//str(map_h-1))
      call put(z//'('//ix//')='//s)
      call put('end do')
      call put('end do')
      call put('end do')
    else if(period>1)then
      call put('do l=0,'//str(v(i)%n-1)//','//str(period))
      call put('do j=0,'//str(period-1))
      call put(z//'('//ix//')='//s)
      call put('end do')
      call put('end do')
    else
      if(eligible.and.ops>0.and..not.library)then
        if(target=='gpu'.or.(target=='auto'.and.v(i)%n>=1048576.and.ops>=4))call metal(i,s)
      end if
      call put('do i=0,'//str(v(i)%n-1))
      call put(z//'(i)='//s)
      call put('end do')
      if(v(i)%gpu)call put('end if')
    end if
  end subroutine
  subroutine short_row(x,y,z,m,k,n,precision)
    character(*),intent(in)::x,y,z,precision
    integer,intent(in)::m,k,n
    character(:),allocatable::col
    col=str(n)
    call put('block')
    call put('real('//precision//') :: row_acc(0:'//str(n-1)//')')
    call put('do r=0,'//str(m-1))
    call put('row_acc=0')
    call put('do l=0,'//str(k-1))
    ! Explicit element assignments avoid an array temporary per reduction
    ! step in Flang. The independent column loop can still be vectorized.
    call put('do j=0,'//str(n-1))
    call put('row_acc(j)=row_acc(j)+'//x//'(r*'//str(k)//'+l)*'//y//'(l*'//col//'+j)')
    call put('end do')
    call put('end do')
    call put(z//'(r*'//col//':(r+1)*'//col//'-1)=row_acc')
    call put('end do')
    call put('end block')
  end subroutine
