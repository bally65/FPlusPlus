  ! Geometrically growing storage. Limits are input budgets, not allocation sizes.
  subroutine budget(key,default_value,minimum,maximum,n)
    character(*),intent(in)::key
    integer,intent(in)::default_value,minimum,maximum
    integer,intent(out)::n
    character(32)raw
    integer code,ios
    call get_environment_variable(key,raw,status=code)
    n=default_value
    if(code==1)return
    if(code==0.and.len_trim(raw)>0.and.verify(trim(raw),'0123456789')==0)then
      read(raw,*,iostat=ios)n
      if(ios==0)then
        if(n>=minimum.and.n<=maximum)return
      end if
    end if
    write(error_unit,'(a)')'fpp: '//key//' must be an integer in ['//str(minimum)//', '//str(maximum)//']'
    stop 1
  end subroutine
  subroutine initialize_tree()
    integer k,rc
    call budget('FPP_MAX_NODES',2000000,1,16000000,cap)
    call budget('FPP_MAX_RECURSION',256,1,2048,max_recursion)
    call budget('FPP_MAX_STEPS',2000000,1,16000000,max_steps)
    call budget('FPP_MAX_LINES',1000000,1,8000000,max_lines)
    call budget('FPP_MAX_LINE_BYTES',1048576,8,16777216,linecap)
    call budget('FPP_MAX_ELEMENTS',268435456,1,1073741823,limit)
    call budget('FPP_MAX_NESTING',128,8,256,max_nesting)
    call budget('FPP_MAX_ITEMS',16777216,1,134217728,container_cap)
    call budget('FPP_MAX_TEXT_BYTES',67108864,16,536870911,text_cap)
    call budget('FPP_MAX_RANK',256,3,4096,max_rank)
    call budget('FPP_MAX_SPECIALIZATIONS',128,1,4096,max_specializations)
    call budget('FPP_MAX_PARAMS',128,1,2048,max_params)
    call budget('FPP_MAX_FIELDS',256,1,8192,max_fields)
    call budget('FPP_MAX_IDENTIFIER',255,4,symbol_width,max_identifier)
    call budget('FPP_MAX_POWER',16,1,4096,max_power)
    maxarg=max(4,max_params,max_fields,max_rank+1)
    allocate(inputs(max_params),stat=rc)
    if(rc/=0)call fail('unable to allocate input table')
    call budget('FPP_MAX_MODULES',256,1,4096,max_modules)
    call budget('FPP_UNROLL',32,0,4096,unroll_limit)
    k=min(2048,cap)
    allocate(records(16),procs(32),v(0:k),aux(k),text_of(k),views(k),stat=rc)
    if(rc/=0)call fail('unable to allocate node storage')
    aux=0;v(0)%d=[0,0,0]
    k=min(512,max_lines)
    allocate(line(k),owner(k),source_line(k),files(max_modules),stat=rc)
    if(rc/=0)call fail('unable to allocate source storage')
    owner=1;source_line=0
  end subroutine
  subroutine grow_graph()
    type(node),allocatable::nodes(:)
    type(string),allocatable::text(:)
    integer,allocatable::links(:),ids(:)
    integer k,j,rc
    if(nn>=cap)call fail('program exceeds node limit (FPP_MAX_NODES='//str(cap)//')',1501)
    k=min(cap,2*ubound(v,1))
    allocate(nodes(0:k),text(k),links(k),ids(k),stat=rc)
    if(rc/=0)call fail('unable to grow graph to '//str(k)//' nodes')
    nodes(:nn)=v(:nn);links=0;links(:nn)=aux(:nn);ids(:nv)=views(:nv)
    do j=1,nn
      call move_alloc(text_of(j)%text,text(j)%text)
    end do
    call move_alloc(nodes,v);call move_alloc(links,aux)
    call move_alloc(text,text_of);call move_alloc(ids,views)
  end subroutine
  subroutine append_line(file_id,row)
    integer,intent(in)::file_id,row
    integer k,j,rc
    type(string),allocatable::lines(:)
    integer,allocatable::unit_ids(:),rows(:)
    if(ns>=max_lines)then
      write(error_unit,'(a)')trim(files(file_id))//':'//str(row)//':1: source line limit (FPP_MAX_LINES='//str(max_lines)//')'
      stop 1
    end if
    if(ns==size(line))then
      k=min(max_lines,2*ns)
      allocate(lines(k),unit_ids(k),rows(k),stat=rc)
      if(rc/=0)call fail('unable to grow source storage')
      do j=1,ns
        call move_alloc(line(j)%text,lines(j)%text)
      end do
      unit_ids(:ns)=owner;rows(:ns)=source_line
      call move_alloc(lines,line);call move_alloc(unit_ids,owner);call move_alloc(rows,source_line)
    end if
    ns=ns+1;ln=ns;idx=1;owner(ns)=file_id;source_line(ns)=row;line(ns)%text=''
  end subroutine
