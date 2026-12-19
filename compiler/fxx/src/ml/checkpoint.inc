  integer(c_int32_t) function checksum(words) result(crc)
    integer(c_int32_t),intent(in)::words(:)
    integer(c_int32_t) table(0:255),v
    integer i,j,idx
    do i=0,255
      v=i
      do j=1,8
        v=ieor(shiftr(v,1),merge(int(z'edb88320',c_int32_t),0,btest(v,0)))
      end do
      table(i)=v
    end do
    crc=not(0)
    do i=1,size(words)
      do j=0,24,8
        idx=ieor(iand(crc,255),ibits(words(i),j,8))
        crc=ieor(shiftr(crc,8),table(idx))
      end do
    end do
    crc=not(crc)
  end function

  integer(c_int) function ad_snapshot(mode,name,length) bind(c,name='fpp_ad_snapshot')
    integer(c_int),value :: mode
    integer(c_size_t),value :: length
    character(c_char),intent(in)::name(*)
    character(:),allocatable :: path
    integer(c_int32_t),allocatable :: packet(:)
    integer(i64) words,bytes,step
    integer n,p,i,rc,fh,close_rc,saved_kind
    logical save
    if(.not.allocated(tape).or.used<1)call abort_ad('empty graph')
    if(length<1.or.length>4096.or.(mode/=0.and.mode/=1))call abort_ad('checkpoint arguments')
    if(iachar(transfer(1_c_int32_t,' '))/=1)call abort_ad('checkpoint requires little endian')
    if(any(name(:length)==c_null_char))call abort_ad('checkpoint path')
    path=transfer(name(:length),repeat(" ",int(length)))
    if(len_trim(path)/=len(path))call abort_ad('checkpoint trailing space')
    step=0;saved_kind=0
    save=mode==1
    words=7_i64+5_i64*used
    do i=1,used
      if(tape(i)%op==parameter_node)words=words+2_i64+3_i64*size(tape(i)%x)
    end do
    if(words>268435456.or.4*words>budget-allocated_bytes)call abort_ad('checkpoint memory')
    allocate(packet(words),stat=rc)
    if(rc/=0)call abort_ad('checkpoint allocation')
    ad_snapshot=1
    if(save)then
      packet(1:6)=[int(z'31444146',c_int32_t),1,used,opt,transfer(updates,[0,0])]
    else
      open(newunit=fh,file=path,status='old',action='read',access='stream',form='unformatted',iostat=rc)
      if(rc/=0)return
      bytes=0
      inquire(unit=fh,size=bytes,iostat=rc)
      if(rc==0.and.bytes==4*words)then
        read(fh,iostat=rc)packet
      else
        rc=1
      end if
      close(fh,iostat=close_rc)
      if(rc/=0.or.close_rc/=0)return
      ad_snapshot=2
      if(packet(words)/=checksum(packet(:words-1)))return
      if(any(packet(1:3)/=[int(z'31444146',c_int32_t),1,used]))return
      saved_kind=packet(4)
      step=transfer(packet(5:6),0_i64)
      if(step<0.or.saved_kind<0.or.saved_kind>2)return
      if((step==0).neqv.(saved_kind==0))return
    end if
    p=7
    do i=1,used
      associate(t=>tape(i))
        if(save)then
          packet(p:p+4)=[t%op,t%n,t%m,t%a,t%b]
        else
          if(any(packet(p:p+4)/=[t%op,t%n,t%m,t%a,t%b]))return
        end if
        p=p+5
        if(t%op/=parameter_node)cycle
        if(save)then
          packet(p:p+1)=transfer(t%iterations,[0,0])
        else
          if(transfer(packet(p:p+1),0_i64)<0.or.transfer(packet(p:p+1),0_i64)>step)return
        end if
        p=p+2
        n=size(t%x)
        if(save)then
          packet(p:p+n-1)=transfer(t%x,[0])
          packet(p+n:p+2*n-1)=transfer(t%velocity,[0])
          packet(p+2*n:p+3*n-1)=transfer(t%second,[0])
        else
          if(any(ibits(packet(p:p+3*n-1),23,8)==255))return
          if(any(transfer(packet(p+2*n:p+3*n-1),[0.0_sp])<0))return
        end if
        p=p+3*n
      end associate
    end do
    if(p/=words)call abort_ad('checkpoint word count')
    if(save)then
      packet(p)=checksum(packet(:p-1))
      open(newunit=fh,file=path,status='new',action='write',access='stream',form='unformatted',iostat=rc)
      if(rc/=0)return
      write(fh,iostat=rc)packet
      if(rc/=0)then
        close(fh,status='delete',iostat=close_rc)
        return
      end if
      close(fh,iostat=rc)
      if(rc/=0)return
    else
      ! Do not touch any trained state until the entire snapshot was checked.
      p=7
      do i=1,used
        p=p+5
        associate(t=>tape(i))
          if(t%op/=parameter_node)cycle
          t%iterations=transfer(packet(p:p+1),0_i64)
          p=p+2
          n=size(t%x)
          t%x=reshape(transfer(packet(p:p+n-1),[0.0_sp]),shape(t%x))
          t%velocity=reshape(transfer(packet(p+n:p+2*n-1),[0.0_sp]),shape(t%x))
          t%second=reshape(transfer(packet(p+2*n:p+3*n-1),[0.0_sp]),shape(t%x))
          p=p+3*n
        end associate
      end do
      updates=step;opt=saved_kind
      last_output=0;last_backward=0
    end if
    ad_snapshot=0
  end function
