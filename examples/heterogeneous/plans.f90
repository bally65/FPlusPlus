! Use the compiler's content-addressed plan store. A saved entry is a
! candidate ID, never an unchecked dimension, pointer or path.
include 'cache.inc'
module vision_plans
  use fx_plan_cache
  use iso_c_binding
  implicit none
  character(:),allocatable,save :: target
  character(64),save :: key
contains
  integer(c_int) function find_plan(model,n,base,m,width,threshold,thermal,stage,move,power) bind(c,name='fpp_v_find')
    character(c_char),intent(in)::model(*),base(*)
    integer(c_size_t),value::n,m
    integer(c_int),value :: width,threshold,thermal
    integer(c_int64_t),value :: stage,move,power
    character(:),allocatable :: dir,data,exe,home
    character(160) :: record
    character(256) :: version
    character(4256) :: files(10)
    integer l,i
    find_plan=-1
    if(min(n,m)<1.or.max(n,m)>4096)return
    dir=transfer(model(:n),repeat(' ',int(n)))
    data=transfer(base(:m),repeat(' ',int(m)))
    call get_command_argument(0,length=l)
    if(l<1.or.l>4096)return
    allocate(character(l)::exe)
    call get_command_argument(0,exe)
    home=exe(:index(exe,'/',back=.true.))
    write(version,'(a,3(1x,i0))')'F++ classifier plan v1',stage,move,power
    ! Fixed slots prevent a dynamic length array constructor from multiplying
    ! the wrong string length when the executable and the data paths differ.
    files(1)=exe
    files(2)=home//'libvision.dylib'
    files(3)=home//'kernels.metallib'
    files(4)=dir//'/vision.bin'
    files(5)=dir//'/rows'
    files(6)=dir//'/vision.mlmodelc/model.mil'
    files(7)=dir//'/vision.mlmodelc/metadata.json'
    files(8)=dir//'/vision.mlmodelc/coremldata.bin'
    files(9)=dir//'/vision.mlmodelc/weights/weight.bin'
    files(10)=data//'/images'
    call cache_prepare(version,files)
    call cache_open([width,threshold,thermal],target,key,record)
    if(key=='')return
    do i=0,16
      if(record==cache_record(key,[i,0,0,0]))then
        find_plan=i
        return
      end if
    end do
  end function

  integer(c_int) function save_plan(index) bind(c,name='fpp_v_store')
    integer(c_int),value :: index
    save_plan=0
    if(.not.allocated(target))return
    if(index<0.or.index>16.or.len(target)==0.or.key=='')return
    call cache_save(target,cache_record(key,[index,0,0,0]))
    save_plan=1
  end function
end module
