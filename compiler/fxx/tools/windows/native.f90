! Windows CPU host launcher. The same parser and emitter as the POSIX CLI
! live in the adjacent fplus.exe. Uses the Windows process API directly.
program fpp_windows
  use iso_c_binding
  use iso_fortran_env,only:error_unit
  implicit none
  type,bind(c)::startup_info
    integer(c_int32_t) bytes
    type(c_ptr) reserved,desktop,title
    integer(c_int32_t) x,y,width,height,chars_x,chars_y,fill,flags
    integer(c_int16_t) show,extra
    type(c_ptr) reserved2,in_handle,out_handle,err_handle
  end type
  type,bind(c)::process_info
    type(c_ptr) process,thread
    integer(c_int32_t) process_id,thread_id
  end type
  interface
    function module_path(h,buf,n) bind(c,name="GetModuleFileNameA") result(m)
      import
      type(c_ptr),value::h
      character(c_char),intent(out)::buf(*)
      integer(c_int),value::n
      integer(c_int) m
    end function
    function temp_path(n,buf) bind(c,name="GetTempPathA")result(m)
      import
      integer(c_int),value::n
      character(c_char),intent(out)::buf(*)
      integer(c_int) m
    end function
    function reserve(path,prefix,unique,buf) bind(c,name="GetTempFileNameA")result(ok)
      import
      character(c_char),intent(in)::path(*),prefix(*)
      integer(c_int),value::unique
      character(c_char),intent(out)::buf(*)
      integer(c_int) ok
    end function
    function absolute(path,n,buf,last)bind(c,name="GetFullPathNameA")result(m)
      import
      character(c_char),intent(in)::path(*)
      integer(c_int),value::n
      character(c_char),intent(out)::buf(*)
      type(c_ptr),value::last
      integer(c_int) m
    end function
    function publish(path,final) bind(c,name="MoveFileA")result(ok)
      import
      character(c_char),intent(in)::path(*),final(*)
      integer(c_int) ok
    end function
    function remove_file(path) bind(c,name="DeleteFileA")result(ok)
      import
      character(c_char),intent(in)::path(*)
      integer(c_int) ok
    end function
    function setenv(key,value)bind(c,name="SetEnvironmentVariableA")result(ok)
      import
      character(c_char),intent(in)::key(*),value(*)
      integer(c_int) ok
    end function
    function create(app,line,proc_attr,thread_attr,inherit,flags,env,cwd,si,pi)bind(c,name="CreateProcessA")result(ok)
      import
      type(c_ptr),value::app,proc_attr,thread_attr,env,cwd
      character(c_char),intent(inout)::line(*)
      integer(c_int),value::inherit,flags
      type(startup_info),intent(in)::si
      type(process_info),intent(out)::pi
      integer(c_int) ok
    end function
    function wait_for_child(process,timeout)bind(c,name="WaitForSingleObject")result(status)
      import
      type(c_ptr),value::process
      integer(c_int32_t),value::timeout
      integer(c_int32_t) status
    end function
    function exit_value(process,status)bind(c,name="GetExitCodeProcess")result(ok)
      import
      type(c_ptr),value::process
      integer(c_int32_t),intent(out)::status
      integer(c_int) ok
    end function
    function release(handle)bind(c,name="CloseHandle")result(ok)
      import
      type(c_ptr),value::handle
      integer(c_int) ok
    end function
  end interface
  character(*),parameter::nul=c_null_char
  character(260) buf
  character(512) args(40)
  character(:),allocatable::extra
  character(:),allocatable::directory,mode,input,destination,tmp,host,device,binary,operator,action
  integer n,i,count
  integer(c_intptr_t) rc
  logical exists,deny,use_flang,m1,stable,native,borrow,selected,services
  host=''
  device=''
  binary=''
  destination=''
  n=module_path(c_null_ptr,buf,len(buf))
  if(n<1.or.n>=len(buf))call fail("cannot resolve launcher")
  directory=parent(portable(buf(:n)))
  operator=directory//'fplus.exe'
  count=command_argument_count()
  if(count==1)then
    if(arg(1)=='--features')then
      call feature_matrix()
      stop 0,quiet=.true.
    end if
    if(arg(1)=='--version')then
      print '(a)',"F++ 1.4.0-dev (Windows CPU preview)"
      stop 0,quiet=.true.
    end if
  end if
  if(count<2)call usage()
  mode=arg(1)
  if(mode/="check".and.mode/="emit".and.mode/="build")call usage()
  input=full_name(arg(2))
  deny=.false.
  use_flang=.false.;m1=.false.;stable=.false.;native=.false.;borrow=.false.;selected=.false.
  extra='';services=.false.
  i=3
  do while(i<=count)
    select case(arg(i))
    case("--flang")
      if(mode/="build")call usage()
      use_flang=.true.
    case("--std=m1","--std=1.4")
      if(selected)call fail("choose a single standard")
      selected=.true.;m1=arg(i)=="--std=m1"
    case("--stable-output")
      stable=.true.
    case("--services")
      native=.true.;services=.true.
    case("--system")
      native=.true.
    case("--borrow-check")
      native=.true.;borrow=.true.
    case("--link")
      if(i==count.or.len(extra)>0.or.mode/="build")call usage()
      i=i+1;extra=full_name(arg(i))
      if(len(extra)<3)call usage()
      if(extra(len(extra)-1:)/=".o".and.extra(len(extra)-1:)/=".a")call fail("expected native .o or .a")
      inquire(file=extra,exist=exists)
      if(.not.exists)call fail("missing native input")
    case("--deny-unsafe")
      deny=.true.
    case("-o")
      if(i==count.or.len(destination)>0)call usage()
      i=i+1
      destination=full_name(arg(i))
    case default
      call usage()
    end select
    i=i+1
  end do
  if((mode=="check").neqv.(len(destination)==0))call usage()
  if(len(destination)>0)then
    inquire(file=destination,exist=exists)
    if(exists)call fail("choose a new output file")
  end if
  call environment("FPLUS_RUNTIME",directory//"runtime")
  call environment("FPLUS_STDLIB",directory//"stdlib")
  call environment("FPLUS_MODULE_DIR","")
  call environment("FPLUS_LSP_OVERLAY","")
  call environment("FPLUS_PACKAGE_DIR","")
  if(services.and.(borrow.or.m1.or.deny))call fail("local services need the explicit 1.4 native interface")
  if(services.and.mode=="build")then
    inquire(file=directory//"services.o",exist=exists)
    if(.not.exists)call fail("rebuild the host with FPP_WINDOWS_SERVICES=1 and the OpenSSL and SQLite packages")
  end if
  if((m1.or.borrow.or.deny).and.len(extra)>0)call fail("checked programs cannot link native inputs")
  call environment("FPP_M1",merge("1","0",m1))
  call environment("FPP_ARRAY_PREVIEW",merge("1","0",m1))
  call environment("FPP_STABLE_OUTPUT",merge("1","0",stable.or.m1))
  call environment("FPP_BORROW_CHECK",merge("1","0",borrow.or.m1))
  call environment("FPLUS_SYSTEM",merge("1","0",native))
  call environment("FPLUS_FLANG_ARM_ABI",merge("1","0",use_flang))
  call environment("FPP_GNU_SIGNED_LOWERING",merge("1","0",.not.use_flang))
  call environment("FPP_DENY_UNSAFE",merge("1","0",deny))
  n=temp_path(len(buf),buf)
  if(n<1.or.n>=len(buf))call fail("cannot resolve temporary folder")
  tmp=portable(buf(:n))
  if(mode=="emit")then
    call unique_file(parent(destination),host)
  else
    call unique_file(tmp,host)
  end if
  call unique_file(tmp,device)
  action='cpu'
  if(mode=='check')action='check'
  ! Populate fixed-size slots explicitly. Some compiler/target pairs
  ! truncate an array constructor of deferred-length path arguments.
  args(1)=operator
  args(2)=input
  args(3)=action
  args(4)=host
  args(5)=device
  rc=invoke(args(:5))
  if(rc/=0)call fail("translation failed")
  select case(mode)
  case("check")
    inquire(file=device//".unchecked",exist=exists)
    if(exists)write(error_unit,'(a)')"fpp: templates without a call were not instantiated"
    print '(a)',"OK (front end)"
  case("emit")
    if(publish(host//nul,destination//nul)==0)call fail("could not publish source")
    host=''
  case("build")
    call unique_file(parent(destination),binary)
    if(use_flang)then
      args(:10)=[character(512)::"flang.exe","-O2","-ffree-form","-ffp-contract=off","-fno-fast-math", &
                  "--rtlib=compiler-rt","-fuse-ld=lld","-static","-x","f95"]
      args(11)=host
      n=11
      call native_objects()
      args(n+1:n+5)=[character(512)::"-lc++","-lc++abi","-lunwind","-lwinpthread","-o"]
      args(n+6)=binary
      rc=invoke(args(:n+6))
      if(rc/=0)call fail("native build failed with flang.exe")
    else
      args(:10)=[character(512)::"gfortran.exe","-std=f2018","-ffree-form","-ffree-line-length-none", &
                  "-O3","-ffp-contract=off","-fno-fast-math","-static","-x","f95"]
      args(11)=host
      n=11
      call native_objects()
      if(native)then
        n=n+1;args(n)="-lwinpthread"
      end if
      n=n+1;args(n)="-fno-backtrace"
      if(m1)then
        args(n+1:n+3)=[character(512)::"-frounding-math","-fsignaling-nans","-fprotect-parens"]
        n=n+3
      end if
      args(n+1)="-o"
      args(n+2)=binary
      rc=invoke(args(:n+2))
      if(rc/=0)call fail("native build failed with gfortran.exe")
    end if
    if(publish(binary//nul,destination//nul)==0)call fail("could not publish executable")
    binary=''
  end select
  call cleanup()
contains
  subroutine feature_matrix()
    integer file,ios
    character(2048) row
    open(newunit=file,file=directory//"features.json",status="old",action="read",iostat=ios)
    if(ios/=0)call fail("cannot open features.json")
    do
      read(file,'(a)',iostat=ios)row
      if(ios<0)exit
      if(ios>0)call fail("cannot read features.json")
      write(*,'(a)')trim(row)
    end do
    close(file)
  end subroutine

  subroutine native_objects()
    if(.not.native.and.len(extra)==0)return
    args(n+1)="-x";args(n+2)="none";n=n+2
    if(services)then
      n=n+1;args(n)=directory//"services.o"
      args(n+1:n+7)=[character(512)::"-lsqlite3","-lcrypto","-lcrypt32","-lws2_32","-lbcrypt","-ladvapi32","-luser32"]
      n=n+7
    else if(native)then
      n=n+1;args(n)=directory//"system.o"
    end if
    if(len(extra)>0)then
      n=n+1;args(n)=extra
    end if
  end subroutine

  subroutine cleanup()
    integer ignored
    if(len(host)>0)ignored=remove_file(host//nul)
    if(len(device)>0)then
      ignored=remove_file(device//nul)
      ignored=remove_file(device//".unchecked"//nul)
    end if
    if(len(binary)>0)ignored=remove_file(binary//nul)
  end subroutine

  subroutine fail(msg)
    character(*),intent(in)::msg
    call cleanup()
    write(error_unit,'(a)')"fpp: "//msg
    stop 1,quiet=.true.
  end subroutine

  subroutine usage()
    call fail('use check SOURCE or emit|build SOURCE -o NEW_FILE [--flang] [--std=m1] [--system] [--borrow-check]')
  end subroutine

  function arg(position) result(s)
    integer,intent(in)::position
    character(:),allocatable::s
    integer length,code
    character(512) raw
    call get_command_argument(position,raw,length,code)
    if(code/=0.or.length<1.or.length>=len(raw))call fail("missing or oversized argument")
    s=raw(:length)
    if(index(s,'"')/=0.or.index(s,achar(10))/=0.or.index(s,achar(13))/=0)call fail("unsupported path character")
  end function

  function portable(raw)result(s)
    character(*),intent(in)::raw
    character(:),allocatable::s
    integer j
    s=raw
    do j=1,len(s)
      if(s(j:j)==achar(92))s(j:j)='/'
    end do
  end function

  function full_name(raw)result(s)
    character(*),intent(in)::raw
    character(:),allocatable::s
    character(260) data
    integer m
    m=absolute(raw//nul,len(data),data,c_null_ptr)
    if(m<1.or.m>=len(data))call fail("path too long")
    s=portable(data(:m))
  end function

  function parent(s)result(p)
    character(*),intent(in)::s
    character(:),allocatable::p
    integer k
    k=index(s,'/',back=.true.)
    if(k<1)call fail("expected absolute path")
    p=s(:k)
  end function

  subroutine environment(key,value)
    character(*),intent(in)::key,value
    if(setenv(key//nul,value//nul)==0)call fail("cannot set "//key)
  end subroutine

  subroutine unique_file(path,output)
    character(*),intent(in)::path
    character(:),allocatable,intent(inout)::output
    character(260) data
    integer m
    if(reserve(path//nul,"FPP"//nul,0_c_int,data)==0)call fail("temporary file unavailable")
    m=index(data,nul)
    if(m<=1)call fail("invalid temporary path")
    output=portable(data(:m-1))
  end subroutine

  function invoke(arguments)result(status)
    character(*),intent(in)::arguments(:)
    integer(c_intptr_t) status
    character(8192) command
    type(startup_info) si
    type(process_info) pi
    integer(c_int32_t) code
    integer j,ignored
    status=-1
    command=''
    do j=1,size(arguments)
      ! All tokens are trusted option names or normalized, quoted paths.
      if(index(arguments(j),'"')/=0)return
      if(len_trim(command)+len_trim(arguments(j))+4>len(command))return
      if(j==1)then
        command='"'//trim(arguments(j))//'"'
      else
        command=trim(command)//' "'//trim(arguments(j))//'"'
      end if
    end do
    command=trim(command)//nul
    si%bytes=int(c_sizeof(si),c_int32_t)
    si%reserved=c_null_ptr;si%desktop=c_null_ptr;si%title=c_null_ptr
    si%x=0;si%y=0;si%width=0;si%height=0;si%chars_x=0;si%chars_y=0;si%fill=0;si%flags=0
    si%show=0;si%extra=0;si%reserved2=c_null_ptr
    si%in_handle=c_null_ptr;si%out_handle=c_null_ptr;si%err_handle=c_null_ptr
    if(create(c_null_ptr,command,c_null_ptr,c_null_ptr,1,0,c_null_ptr,c_null_ptr,si,pi)==0)return
    ignored=release(pi%thread)
    if(wait_for_child(pi%process,-1_c_int32_t)==0)then
      if(exit_value(pi%process,code)/=0)status=code
    end if
    ignored=release(pi%process)
  end function
end program
