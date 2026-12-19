  subroutine initialize_symbols()
    integer rc
    allocate(namespaces(32),functions(64),links(256),linkowner(256),linkname(256),names(512),binding(512), &
      modstate(max_modules),modfirst(max_modules),modlast(max_modules),modnames(max_modules),stat=rc)
    if(rc/=0)call fail('unable to allocate symbol tables')
    call expand_index(fn_names)
    call expand_index(local_names)
    call expand_index(module_aliases)
    call expand_index(imported_names)
    modstate=0;modfirst=0;modlast=0;modnames=''
  end subroutine
  subroutine grow_links()
    integer,allocatable::a(:),b(:)
    integer rc
    character(symbol_width),allocatable::c(:)
    allocate(a(2*nlinks),b(2*nlinks),c(2*nlinks),stat=rc)
    if(rc/=0)call fail('unable to grow module imports')
    a(:nlinks)=links;b(:nlinks)=linkowner
    c(:nlinks)=linkname;call move_alloc(c,linkname)
    call move_alloc(a,links);call move_alloc(b,linkowner)
  end subroutine
  subroutine grow_functions()
    type(fn),allocatable::a(:)
    integer rc
    allocate(a(2*nf),stat=rc)
    if(rc/=0)call fail('unable to grow functions')
    a(:nf)=functions
    call move_alloc(a,functions)
  end subroutine
  subroutine grow_bindings()
    character(symbol_width),allocatable::ids(:)
    integer,allocatable::a(:)
    integer rc
    allocate(ids(2*nb),a(2*nb),stat=rc)
    if(rc/=0)call fail('unable to grow bindings')
    ids(:nb)=names;a(:nb)=binding
    call move_alloc(ids,names);call move_alloc(a,binding)
  end subroutine
