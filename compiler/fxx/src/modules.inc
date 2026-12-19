  ! Parse module source into the same arena. Bind only the named functions at
  ! import sites. Helpers resolve in their own module, never in the caller.
  subroutine read_unit(path,id)
    character(*),intent(in)::path,id
    character(4096)::buffer
    character(:),allocatable::s
    character q
    integer u,rc,n,i,row,chunk
    if(nfiles>=size(files))call fail('too many source files (FPP_MAX_MODULES='//str(max_modules)//')')
    if(len(path)>len(files(1)))call fail('path too long')
    open(newunit=u,file=path,action='read',status='old',iostat=rc)
    if(rc/=0)call fail('cannot read '//path)
    nfiles=nfiles+1
    files(nfiles)=path;modnames(nfiles)=id;modfirst(nfiles)=ns+1
    if(borrow_check.and.any(id==[character(13)::'system_status','threads','memory']))then
      if(.not.trusted_storage_unit(nfiles))call fail('borrow check forbids shadowing '//id,1604)
      if(.not.system_mode.and..not.checking)call fail('add --system for the checked runtime',1604)
    end if
    modstate(nfiles)=1
    row=0
    do
      s=''
      do
        read(u,'(a)',size=chunk,advance='no',iostat=rc)buffer
        if(rc/=0.and.rc/=iostat_end.and.rc/=iostat_eor)call fail('cannot read '//path)
        if(len(s)+chunk>linecap)then
          call append_line(nfiles,row+1)
          idx=linecap+1
          call fail('line exceeds FPP_MAX_LINE_BYTES='//str(linecap))
        end if
        s=s//buffer(:chunk)
        if(rc/=0)exit
      end do
      n=len(s)
      if(rc==iostat_end.and.n==0)exit
      row=row+1;call append_line(nfiles,row)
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
      line(ns)%text=trim(s(:n))
      if(deny_unsafe)then
        call check_unsafe_tokens()
      else if(borrow_check)then
        if(.not.trusted_storage_unit(nfiles))call check_unsafe_tokens()
      end if
      if(index(line(ns)%text,achar(9))>0)call fail('use spaces for indentation')
      if(rc==iostat_end)exit
    end do
    close(u)
    modlast(nfiles)=ns
  end subroutine

  integer function space_id(id,who)result(file)
    character(*),intent(in)::id
    integer,intent(in)::who
    integer h,code
    file=0
    if(nspace==0)return
    code=key_code(id,who)
    h=module_aliases%heads(iand(code,ubound(module_aliases%heads,1)))
    do while(h>0)
      if(module_aliases%codes(h)==code.and.namespaces(h)%owner==who)then
        if(namespaces(h)%alias==id)then
          file=namespaces(h)%file
          return
        end if
      end if
      h=module_aliases%previous(h)
    end do
  end function
  function qualified_ident()result(s)
    character(:),allocatable::s,member
    s=ident()
    if(space_id(s,owner(ln))==0)return
    call need('.')
    member=ident()
    s=s//'::'//member
    if(resolve(s,owner(ln))==0)call fail('no declaration '//s)
  end function
  integer function resolve(id,who)result(f)
    character(*),intent(in)::id
    integer,intent(in)::who
    integer h,q,file,code
    q=index(id,'::')
    if(q>0)then
      file=space_id(id(:q-1),who)
      f=declared_function(id(q+2:),file)
      return
    end if
    f=declared_function(id,who)
    if(f/=0.or.nlinks==0)return
    code=key_code(id,who)
    h=imported_names%heads(iand(code,ubound(imported_names%heads,1)))
    do while(h>0)
      if(imported_names%codes(h)==code.and.linkowner(h)==who)then
        if(linkname(h)==id)then
          f=links(h)
          return
        end if
      end if
      h=imported_names%previous(h)
    end do
  end function

  recursive subroutine import_line(whole_module)
    logical,intent(in)::whole_module
    type(namespace),allocatable :: tmp_space(:)
    integer pos,at,me,unitno,j,tmp,rc
    character(1024) lib
    character(:),allocatable::id,path,fun
    logical exists
    me=owner(ln)
    id=ident()
    if(.not.whole_module)then
      if(ident()/='import')call fail('expected import')
    end if
    do unitno=1,nfiles
      if(modnames(unitno)==id)exit
    end do
    if(unitno<=nfiles)then
      if(modstate(unitno)==1)call fail('import cycle via '//id,1301)
    else
      ! All local modules live beside the entry point. No network imports.
      call get_environment_variable('FPLUS_MODULE_DIR',lib,status=rc)
      path=filename(:index(filename,'/',back=.true.))//id//'.fplus'
      if(rc==0.and.len_trim(lib)>0)path=trim(lib)//'/'//id//'.fplus'
      block
        character(1024) :: overlay
        character(:),allocatable::candidate
        call get_environment_variable('FPLUS_LSP_OVERLAY',overlay,status=rc)
        if(rc==0.and.len_trim(overlay)>0)then
          candidate=trim(overlay)//'/'//id//'.fplus'
          inquire(file=candidate,exist=exists)
          if(exists)path=candidate
        end if
      end block
      inquire(file=path,exist=exists)
      if(.not.exists)then
        call get_environment_variable('FPLUS_PACKAGE_DIR',lib,status=rc)
        if(rc==0.and.len_trim(lib)>0)then
          path=trim(lib)//'/'//id//'.fplus'
          inquire(file=path,exist=exists)
        end if
      end if
      if(.not.exists)then
        call get_environment_variable('FPLUS_STDLIB',lib,status=rc)
        if(rc/=0.or.len_trim(lib)==0)call fail('module not found: '//id,1302)
        path=trim(lib)//'/'//id//'.fplus'
        inquire(file=path,exist=exists)
        if(.not.exists)call fail('module not found: '//id,1302)
      end if
      if(path==trim(filename))call fail('cannot import entry point')
      pos=idx;at=ln
      call read_unit(path,id)
      unitno=nfiles
      call block_parse(modfirst(unitno),modlast(unitno),0,tmp)
      modstate(unitno)=2
      idx=pos;ln=at
    end if
    if(whole_module)then
      fun=id
      if(keyword('as'))fun=ident()
      if(resolve(fun,me)/=0.or.space_id(fun,me)/=0)call fail('duplicate module alias '//fun)
      if(me==1.and.any(names(:nb)==fun))call fail('module alias conflicts with a variable '//fun)
      if(nspace==size(namespaces))then
        allocate(tmp_space(2*nspace),stat=rc)
        if(rc/=0)call fail('unable to grow namespace table')
        tmp_space(:nspace)=namespaces
        call move_alloc(tmp_space,namespaces)
      end if
      nspace=nspace+1
      namespaces(nspace)=namespace(fun,unitno,me)
      call push_name(module_aliases,fun,me)
      return
    end if
    do
      fun=ident()
      j=resolve(fun,unitno)
      if(j==0)call fail('no function '//fun//' in module '//id)
      if(keyword('as'))fun=ident()
      if(resolve(fun,me)/=0.or.space_id(fun,me)/=0)call fail('duplicate function '//fun)
      if(nlinks==size(links))call grow_links()
      nlinks=nlinks+1;links(nlinks)=j;linkowner(nlinks)=me;linkname(nlinks)=fun
      call push_name(imported_names,fun,me)
      if(.not.eat(','))exit
    end do
  end subroutine
