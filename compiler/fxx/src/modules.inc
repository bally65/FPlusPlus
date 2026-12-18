  ! Parse module source into the same arena. Bind only the named functions at
  ! import sites. Helpers resolve in their own module, never in the caller.
  subroutine read_unit(path,id)
    character(*),intent(in)::path,id
    character(linecap+1)::s
    character q
    integer u,rc,n,i,row
    if(nfiles>=size(files))call fail('too many source files')
    if(len(path)>len(files(1)))call fail('path too long')
    open(newunit=u,file=path,action='read',status='old',iostat=rc)
    if(rc/=0)call fail('cannot read '//path)
    nfiles=nfiles+1
    files(nfiles)=path;modnames(nfiles)=id;modfirst(nfiles)=ns+1
    modstate(nfiles)=1
    row=0
    do
      read(u,'(a)',size=n,advance='no',iostat=rc)s
      if(rc==iostat_end)exit
      if(rc/=iostat_eor)call fail('read failed or line longer than 2048 bytes')
      if(ns>=size(line))call fail('too many source lines')
      ns=ns+1;ln=ns;idx=1;row=row+1
      owner(ns)=nfiles;source_line(ns)=row
      if(n>0)then
        if(s(n:n)==achar(13))n=n-1
      end if
      q=' '
      do i=1,n
        if(q/=' ')then
          if(s(i:i)==q)q=' '
        else if(s(i:i)=='#')then
          n=i-1;exit
        else if(s(i:i)=='"'.or.s(i:i)=="'")then
          q=s(i:i)
        end if
      end do
      line(ns)=s(:n)
      if(index(line(ns),achar(9))>0)call fail('use spaces for indentation')
    end do
    close(u)
    modlast(nfiles)=ns
  end subroutine

  integer function resolve(id,who)result(f)
    character(*),intent(in)::id
    integer,intent(in)::who
    integer h
    do f=1,nf
      if(functions(f)%unit_id==who.and.functions(f)%name==id)return
    end do
    do h=1,nlinks
      if(linkowner(h)==who.and.functions(links(h))%name==id)then
        f=links(h);return
      end if
    end do
    f=0
  end function

  recursive subroutine import_line()
    integer pos,at,me,unitno,j,tmp,rc
    character(1024) lib
    character(:),allocatable::id,path,fun
    logical exists
    me=owner(ln)
    id=ident()
    if(ident()/='import')call fail('expected import')
    do unitno=1,nfiles
      if(modnames(unitno)==id)exit
    end do
    if(unitno<=nfiles)then
      if(modstate(unitno)==1)call fail('import cycle via '//id)
    else
      ! All local modules live beside the entry point. No network imports.
      call get_environment_variable('FPLUS_MODULE_DIR',lib,status=rc)
      path=filename(:index(filename,'/',back=.true.))//id//'.fplus'
      if(rc==0.and.len_trim(lib)>0)path=trim(lib)//'/'//id//'.fplus'
      inquire(file=path,exist=exists)
      if(.not.exists)then
        call get_environment_variable('FPLUS_STDLIB',lib,status=rc)
        if(rc/=0.or.len_trim(lib)==0)call fail('module not found: '//id)
        path=trim(lib)//'/'//id//'.fplus'
        inquire(file=path,exist=exists)
        if(.not.exists)call fail('module not found: '//id)
      end if
      if(path==trim(filename))call fail('cannot import entry point')
      pos=idx;at=ln
      call read_unit(path,id)
      unitno=nfiles
      call block_parse(modfirst(unitno),modlast(unitno),0,tmp)
      modstate(unitno)=2
      idx=pos;ln=at
    end if
    do
      fun=ident()
      j=resolve(fun,unitno)
      if(j==0)call fail('no function '//fun//' in module '//id)
      if(resolve(fun,me)/=0)call fail('duplicate function '//fun)
      if(nlinks==size(links))call fail('import limit')
      nlinks=nlinks+1;links(nlinks)=j;linkowner(nlinks)=me
      if(.not.eat(','))exit
    end do
  end subroutine
