  ! Only generated partN.o names are accepted. User module names and data
  ! never become paths in the batch protocol. The shell owns the directory
  ! policy. All restored bytes are copied into a private, fresh build.
  logical function valid_part(name)
    character(*),intent(in) :: name
    integer :: n
    n=len(name)
    valid_part=.false.
    if(n<7.or.n>16)return
    valid_part=name(1:4)=='part'.and.name(n-1:) == '.o'.and.verify(name(5:n-2),digits)==0
  end function

  logical function valid_sha(text)
    character(*),intent(in) :: text
    valid_sha=len(text)==64.and.verify(text,digits//'abcdef')==0
  end function

  subroutine unit_index(prefix,driver_id)
    character(*),intent(in) :: prefix,driver_id
    character(256) :: line
    character(:),allocatable :: name,source
    character(64) :: key
    integer :: rc,n
    if(.not.valid_sha(driver_id))call reject('invalid module configuration')
    do
      read(*,'(a)',iostat=rc)line
      if(rc==iostat_end)exit
      if(rc/=0)call reject('module input list unreadable')
      name=trim(line)
      if(.not.valid_part(name))call reject('invalid compiled part')
      n=len(name)
      source=prefix//'.'//name(:n-2)//'.f90'
      key=sha256(driver_id//' '//name//nl//sha256(read_file(source))//nl)
      print '(3a)',name,' ',key
    end do
  end subroutine

  subroutine restore_parts(cache,build)
    character(*),intent(in) :: cache,build
    character(256) :: line
    character(:),allocatable :: name,location,data
    character(64) :: key
    character(65) :: expected
    integer :: rc,unit,gap,n
    integer(int64) :: bytes
    do
      read(*,'(a)',iostat=rc)line
      if(rc==iostat_end)exit
      if(rc/=0)call reject('module request list unreadable')
      gap=index(line,' ')
      n=len_trim(line)
      if(gap<2.or.n-gap/=64)call reject('bad module lookup')
      name=line(:gap-1)
      key=line(gap+1:n)
      if(.not.valid_part(name).or..not.valid_sha(key))call reject('invalid module lookup')
      location=cache//'/'//key//'.'//name
      ! An interrupted publication, truncated stamp or missing object is a miss.
      open(newunit=unit,file=location//'.sha256',status='old',action='read', &
        access='stream',form='unformatted',iostat=rc)
      if(rc/=0)cycle
      bytes=0
      inquire(unit=unit,size=bytes,iostat=rc)
      if(rc==0.and.bytes==65)read(unit,iostat=rc)expected
      close(unit)
      if(rc/=0.or.bytes/=65)cycle
      if(expected(65:)/=nl.or..not.valid_sha(expected(:64)))cycle
      open(newunit=unit,file=location,status='old',action='read', &
        access='stream',form='unformatted',iostat=rc)
      if(rc/=0)cycle
      bytes=0
      inquire(unit=unit,size=bytes,iostat=rc)
      if(rc/=0.or.bytes<1.or.bytes>max_packet)then
        close(unit)
        cycle
      end if
      if(allocated(data))deallocate(data)
      allocate(character(bytes)::data,stat=rc)
      if(rc==0)read(unit,iostat=rc)data
      close(unit)
      if(rc/=0)cycle
      if(sha256(data)/=expected(:64))cycle
      call write_file(build//'/'//name,data)
      print '(3a)',name,' ',expected(:64)
    end do
  end subroutine
