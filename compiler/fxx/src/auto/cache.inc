! Persistent plan storage. No shell commands or model/input data in the cache.
! Apple libSystem provides SHA-256, sysctlbyname and atomic same-directory rename.
module fx_plan_cache
  use iso_c_binding
  use iso_fortran_env,only:error_unit
  implicit none
  private
  public :: cache_prepare, cache_open, cache_save, cache_record
  character(64),save :: fingerprint=''
  character(4096),save :: directory=''
  interface
    function digest(data,n,out) bind(c,name='CC_SHA256') result(p)
      import
      type(c_ptr),value::data,out
      integer(c_int),value::n
      type(c_ptr)::p
    end function
    function sha_init(ctx) bind(c,name='CC_SHA256_Init') result(rc)
      import
      type(c_ptr),value::ctx
      integer(c_int)::rc
    end function
    function sha_update(ctx,buf,n) bind(c,name='CC_SHA256_Update') result(rc)
      import
      type(c_ptr),value::ctx,buf
      integer(c_int),value::n
      integer(c_int)::rc
    end function
    function sha_final(buf,ctx) bind(c,name='CC_SHA256_Final') result(rc)
      import
      type(c_ptr),value::buf,ctx
      integer(c_int)::rc
    end function
    function sysctl(key,p,n,q,k) bind(c,name='sysctlbyname') result(rc)
      import
      character(kind=c_char),intent(in)::key(*)
      type(c_ptr),value::p,q
      integer(c_size_t)::n
      integer(c_size_t),value::k
      integer(c_int)::rc
    end function
    function movefile(a,b) bind(c,name='rename') result(rc)
      import
      character(kind=c_char),intent(in)::a(*),b(*)
      integer(c_int)::rc
    end function
    function processid() bind(c,name='getpid') result(pid)
      import
      integer(c_int)::pid
    end function
  end interface
contains
  function hash(data) result(h)
    character(kind=c_char,len=*),intent(in),target::data
    character(64)::h
    integer(c_int8_t),target::out(32)
    type(c_ptr)::p
    p=digest(c_loc(data),int(len(data),c_int),c_loc(out))
    if(.not.c_associated(p))error stop 'SHA-256 unavailable'
    write(h,'(32z2.2)')out
  end function

  function filehash(path) result(h)
    character(*),intent(in)::path
    character(64)::h
    ! CommonCrypto/CommonDigest.h: CC_SHA256_CTX = 2 + 8 + 16 uint32 words.
    integer(c_int32_t),target::ctx(26)
    integer(c_int8_t),target::out(32)
    integer(c_int8_t),allocatable,target::chunk(:)
    integer(c_int64_t)::bytes
    integer u,rc,closed,block
    h=''
    open(newunit=u,file=path,status='old',action='read',access='stream',form='unformatted',iostat=rc)
    if(rc/=0)return
    inquire(unit=u,size=bytes,iostat=rc)
    if(rc==0)allocate(chunk(262144),stat=rc)
    if(rc==0)then
      if(sha_init(c_loc(ctx))/=1)rc=-1
      if(bytes<0)rc=-1
    end if
    if(rc==0)then
      do while(bytes>0)
        block=int(min(bytes,size(chunk,kind=c_int64_t)))
        read(u,iostat=rc)chunk(:block)
        if(rc/=0)exit
        if(sha_update(c_loc(ctx),c_loc(chunk),block)/=1)then
          rc=-1
          exit
        end if
        bytes=bytes-block
      end do
    end if
    close(u,iostat=closed)
    if(rc==0.and.closed==0)then
      if(sha_final(c_loc(out),c_loc(ctx))==1)write(h,'(32z2.2)')out
    end if
  end function

  subroutine cache_prepare(dir,assets)
    character(*),optional,intent(in)::assets(:)
    character(*),intent(in)::dir
    character(32),parameter::devices(*)=[character(32)::'hw.model','machdep.cpu.brand_string','kern.osversion', &
        'hw.ncpu','hw.memsize','hw.cpufamily']
    character(28),parameter::env(*)=[character(28)::'OMP_NUM_THREADS','OMP_THREAD_LIMIT','OMP_WAIT_POLICY', &
        'OMP_PLACES','OMP_PROC_BIND','OMP_STACKSIZE','GOMP_CPU_AFFINITY','GOMP_SPINCOUNT','OMP_SCHEDULE', &
        'OMP_MAX_ACTIVE_LEVELS','VECLIB_MAXIMUM_THREADS','FPP_ANE_ROWS']
    character(512),target::value
    character(4096)::row,path
    character(64)::h,part
    logical :: has_weights,has_gpu,has_model
    integer u,rc,j,l,count
    integer(c_size_t)::nbytes
    fingerprint=''
    call get_environment_variable('FPP_CACHE_DIR',directory,status=rc)
    if(rc/=0.or.len_trim(directory)==0)return
    h=hash('F++ 1.3.0 / fxauto plan format 1')
    do j=1,size(devices)
      nbytes=len(value)
      rc=sysctl(trim(devices(j))//c_null_char,c_loc(value),nbytes,c_null_ptr,0_c_size_t)
      if(rc/=0.or.nbytes==0)return
      h=hash(h//trim(devices(j))//value(:nbytes))
    end do
    do j=1,size(env)
      call get_environment_variable(trim(env(j)),value,length=l,status=rc)
      if(rc<0.or.rc>1)return
      if(rc==0)h=hash(h//trim(env(j))//'='//value(:l))
    end do
    if(present(assets))then
      ! Separate namespaces, shared platform identity and atomic record format.
      if(size(assets)==0.or.len_trim(dir)==0)return
      h=hash(h//trim(dir))
      do j=1,size(assets)
        part=filehash(trim(assets(j)))
        if(part=='')return
        h=hash(h//part)
      end do
      fingerprint=h
      return
    end if
    ! Include actual executable and backend artifacts. Never trust a stale manifest alone.
    part=filehash(dir//'/fxauto')
    if(part=='')return
    h=hash(h//part)
    open(newunit=u,file=dir//'/model.sha256',status='old',action='read',iostat=rc)
    if(rc/=0)return
    has_weights=.false.;has_gpu=.false.;has_model=.false.;count=0
    do
      read(u,'(a)',iostat=rc)row
      if(rc/=0)exit
      if(len_trim(row)<67.or.row(65:66)/='  ')exit
      path=row(67:)
      if(index(path,'..')/=0)exit
      select case(path)
      case('weights.bin')
        has_weights=.true.
      case('gpu.metallib')
        has_gpu=.true.
      case default
        if(index(path,'fxproj.mlmodelc/')/=1)exit
        has_model=.true.
      end select
      count=count+1
      if(count>512)exit
      part=filehash(dir//'/'//trim(path))
      if(part=='' .or. lowercase(part)/=lowercase(row(:64)))exit
      h=hash(h//trim(path)//part)
    end do
    close(u)
    if(is_iostat_end(rc).and.has_weights.and.has_gpu.and.has_model)then
      fingerprint=h
    else
      write(error_unit,'(a)')'F++ cache bypass: bundle verification failed'
    end if
  contains
    pure function lowercase(s)result(v)
      character(*),intent(in)::s
      character(len(s))v
      integer i
      v=s
      do i=1,len(s)
        if(s(i:i)>='A'.and.s(i:i)<='F')v(i:i)=achar(iachar(s(i:i))+32)
      end do
    end function
  end subroutine

  ! Fixed-size canonical records. Callers only compare with locally constructed
  ! candidate strings; file bytes are never parsed as dimensions or worker counts.
  function cache_record(key,fields)result(record)
    character(64),intent(in)::key
    integer,intent(in)::fields(4)
    character(160)::record
    record(:64)=key
    write(record(65:96),'(4z8.8)')fields
    record(97:160)=hash(record(:96))
  end function

  subroutine cache_open(fields,path,key,record)
    integer,intent(in)::fields(:)
    character(:),allocatable,intent(out)::path
    character(64),intent(out)::key
    character(160),intent(out)::record
    character(512)::options
    integer u,rc
    integer(c_int64_t)::bytes
    path='';record='';key=''
    if(fingerprint=='')return
    write(options,'(*(i0,1x))')fields
    key=hash(fingerprint//trim(options))
    path=trim(directory)//'/fxauto-'//key//'.plan'
    open(newunit=u,file=path,status='old',action='read',access='stream',form='unformatted',iostat=rc)
    if(rc/=0)return
    inquire(unit=u,size=bytes,iostat=rc)
    if(rc==0)then
      if(bytes==len(record))read(u,iostat=rc)record
    end if
    close(u)
    if(rc/=0)record=''
  end subroutine

  subroutine cache_save(path,record)
    character(*),intent(in)::path
    character(160),intent(in)::record
    character(64)::suffix
    character(:),allocatable::tmp
    integer u,rc,closed
    integer(c_int64_t)t
    if(len(path)==0)return
    call system_clock(t)
    write(suffix,'(".tmp.",i0,".",i0)')processid(),t
    tmp=path//trim(suffix)
    open(newunit=u,file=tmp,status='new',action='write',access='stream',form='unformatted',iostat=rc)
    if(rc==0)then
      write(u,iostat=rc)record
      close(u,iostat=closed)
      if(rc==0.and.closed==0)then
        if(movefile(tmp//c_null_char,path//c_null_char)==0)return
      end if
      open(newunit=u,file=tmp,status='old',iostat=rc)
      if(rc==0)close(u,status='delete')
    end if
    write(error_unit,'(a)')'F++ cache write skipped: use an existing writable FPP_CACHE_DIR'
  end subroutine
end module
