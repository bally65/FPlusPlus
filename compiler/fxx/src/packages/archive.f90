module fpp_archive
  use fpp_manifest
  implicit none
  character(*),parameter::magic='FPLUS-PACK-1'//nl
  type payload
    character(:),allocatable::bytes
  end type
contains
  function packet_name(p)result(name)
    type(package),intent(in)::p
    character(:),allocatable::name
    name=trim(p%name)//'-'//trim(p%tag)//'.fpk'
  end function

  function make_packet(dir,p)result(blob)
    character(*),intent(in)::dir
    type(package),intent(out)::p
    character(:),allocatable::blob,source
    type(payload),allocatable::part(:)
    integer i,n,cursor,total
    source=read_file(dir//'/fpp.pkg',max_manifest)
    call parse_manifest(source,p)
    if(size(p%modules)==0)call reject('no module to pack')
    allocate(part(2+size(p%modules)))
    call move_alloc(source,part(1)%bytes)
    part(2)%bytes=read_file(dir//'/LICENSE',max_manifest)
    total=len(magic)
    do i=1,size(part)
      if(i>2)part(i)%bytes=read_file(dir//'/'//trim(p%modules(i-2))//'.fplus')
      n=len(part(i)%bytes)
      if(n==0.or.index(part(i)%bytes,achar(0))/=0)call reject('empty entry or NUL in package')
      total=total+10+n
      if(total>max_packet)call reject('bundle exceeds 128 MiB')
    end do
    allocate(character(total)::blob)
    cursor=len(magic)+1
    blob(:cursor-1)=magic
    do i=1,size(part)
      n=len(part(i)%bytes)
      write(blob(cursor:cursor+9),'(i10.10)')n
      cursor=cursor+10
      blob(cursor:cursor+n-1)=part(i)%bytes
      cursor=cursor+n
    end do
    p%digest=sha256(blob)
  end function

  function part(blob,cursor,cap)result(text)
    character(*),intent(in)::blob
    integer,intent(inout)::cursor
    integer,intent(in)::cap
    character(:),allocatable::text
    integer(int64) n
    if(cursor<1.or.cursor+9>len(blob))call reject('truncated packet directory')
    if(verify(blob(cursor:cursor+9),digits)/=0)call reject('invalid length field')
    read(blob(cursor:cursor+9),'(i10)')n
    cursor=cursor+10
    if(n<=0.or.n>cap.or.n>len(blob)-cursor+1)call reject('invalid entry size')
    text=blob(cursor:cursor+n-1)
    cursor=cursor+int(n)
    if(index(text,achar(0))/=0)call reject('NUL in packet')
  end function

  subroutine unpack(path,p,dest,expected)
    character(*),intent(in)::path
    type(package),intent(out)::p
    character(*),optional,intent(in)::dest,expected
    character(:),allocatable::blob,meta,license,code
    character(64) digest
    integer at,i
    blob=read_file(path)
    digest=sha256(blob)
    if(present(expected))then
      if(digest/=expected)call reject('checksum mismatch for '//path)
    end if
    if(len(blob)<len(magic))call reject('truncated packet')
    if(blob(:len(magic))/=magic)call reject('unsupported packet version')
    at=len(magic)+1
    meta=part(blob,at,max_manifest)
    call parse_manifest(meta,p)
    if(size(p%modules)==0)call reject('no modules in packet')
    p%path=path
    p%digest=digest
    license=part(blob,at,max_manifest)
    if(present(dest))then
      call write_file(dest//'/'//trim(p%name)//'.license',license)
      call write_file(dest//'/'//trim(p%name)//'.pkg',meta)
    end if
    do i=1,size(p%modules)
      code=part(blob,at,max_packet)
      if(present(dest))call write_file(dest//'/'//trim(p%modules(i))//'.fplus',code)
    end do
    if(at/=len(blob)+1)call reject('unlisted packet data')
  end subroutine
end module
