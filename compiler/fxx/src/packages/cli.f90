program fpp_packages
  use fpp_resolve
  implicit none
  character(:),allocatable :: cmd,root,stage,registry,list,raw,base,packet,identity,lock,entry
  character(:),allocatable :: heading,id,tag,digest
  type(package) descriptor
  integer arity,i,j,number,off,parsed(3)
  integer,parameter::max_catalog=16777216

  arity=command_argument_count()
  if(arity<2)call reject('missing command or path')
  cmd=argument(1);root=argument(2)
  if(cmd=='unit-index'.or.cmd=='unit-restore')then
    if(arity/=3)call reject('invalid compiler cache command')
    stage=argument(3)
    if(cmd=='unit-index')then
      call unit_index(root,stage)
    else
      call restore_parts(root,stage)
    end if
    stop 0,quiet=.true.
  end if
  if(cmd=='hash')then
    print '(a)',sha256(read_file(root))
    stop 0,quiet=.true.
  end if
  stage=argument(3)
  if(cmd=='pack')then
    packet=make_packet(root,descriptor)
    call write_file(stage,packet)
    print '(a)',packet_name(descriptor)
    stop 0,quiet=.true.
  end if
  if(cmd=='lock')then
    registry=argument(4)
    list=read_file(argument(5),max_catalog)
  else if(cmd=='install'.or.cmd=='verify'.or.cmd=='extract')then
    registry=root//'/.fpp/store'
    if(cmd=='install')registry=argument(4)
    list=read_file(root//'/fpp.lock',max_catalog)
    lock=list
  else
    call reject('unknown command '//cmd)
  end if
  raw=read_file(root//'/fpp.pkg',max_manifest)
  identity=sha256(raw)
  off=1
  if(cmd/='lock')then
    if(next_line(list,off)/='FPP-LOCK 1')call reject('unsupported fpp.lock version')
    if(off>len(list))call reject('truncated lock')
    if(next_line(list,off)/='manifest '//identity)call reject('manifest has changed, refresh fpp.lock explicitly')
  end if
  number=0
  do i=off,len(list)
    if(list(i:i)==nl)number=number+1
  end do
  if(len(list)>0)then
    if(list(len(list):)/=nl)call reject('incomplete catalog')
  end if
  if(number>100000)call reject('registry exceeds 100000 entries')
  allocate(catalog(0:number))
  call parse_manifest(raw,catalog(0))
  catalog(0)%digest=identity
  do i=1,number
    entry=next_line(list,off)
    if(cmd=='lock')then
      if(len(entry)==0.or.verify(entry,letters//digits//'_.-')/=0)call reject('invalid registry entry')
      call unpack(registry//'/'//entry,catalog(i))
      if(entry/=packet_name(catalog(i)))call reject('filename and package identity differ')
    else
      heading=word(entry);id=word(entry);tag=word(entry);digest=word(entry)
      call end_line(entry)
      if(heading/='use')call reject('bad lock directive')
      call valid_name(id)
      parsed=parse_version(tag)
      if(len(digest)/=64.or.verify(digest,digits//'abcdef')/=0)call reject('malformed lock digest')
      if(cmd=='install')then
        base=registry//'/'//id//'-'//tag//'.fpk'
      else
        base=registry//'/'//digest//'.fpk'
      end if
      call unpack(base,catalog(i),expected=digest)
      if(catalog(i)%name/=id.or.any(catalog(i)%version/=parsed))call reject('package identity mismatch')
    end if
  end do
  call resolve_graph()
  if(cmd=='lock')then
    lock=lock_text()
  else
    if(lock/=lock_text())call reject('lock graph does not exactly match project dependencies')
  end if
  do j=1,count_selected
    i=selected(j)
    associate(p=>catalog(i))
      if(cmd=='extract')then
        call unpack(p%path,descriptor,stage,p%digest)
      else if(cmd=='verify')then
        print '(a)',trim(p%name)//' '//trim(p%tag)//' '//trim(p%license)//' '//p%digest
      else
        packet=read_file(p%path)
        if(sha256(packet)/=p%digest)call reject('registry changed during resolution')
        call write_file(stage//'/'//p%digest//'.fpk',packet)
      end if
    end associate
  end do
  if(cmd=='lock'.or.cmd=='install')call write_file(stage//'/fpp.lock',lock)
  if(cmd/='extract')print '(a,i0,a,i0)','resolved ',count_selected,' packages, choices ',decisions
contains
  include 'unit_cache.inc'
  function argument(position)result(value)
    integer,intent(in)::position
    character(:),allocatable::value
    integer n,rc
    if(position>arity)call reject('missing argument')
    call get_command_argument(position,length=n,status=rc)
    if(rc/=0.or.n<1.or.n>4096)call reject('invalid argument length')
    allocate(character(n)::value)
    call get_command_argument(position,value,status=rc)
    if(rc/=0.or.index(value,nl)/=0.or.index(value,achar(13))/=0)call reject('invalid path')
  end function
end program
