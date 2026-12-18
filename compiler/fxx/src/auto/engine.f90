! All output slabs use the same FP32 reference and immutable row-major W.
include 'cache.inc'
module adaptive
  use fx_plan_cache
  use iso_c_binding
  use iso_fortran_env, only:int32,int64,real64,error_unit
  use omp_lib
  use ieee_exceptions,only:ieee_get_flag,ieee_set_flag,ieee_overflow
  use devices
  implicit none
  include 'config.inc'
  type layout
    integer::cpu=0,gpu=0,ane=0,workers=0
  end type
  type(layout),protected::best
  integer,parameter::cap=24, repeats=7
  real(c_float),pointer,contiguous::x(:,:),y(:,:)
  real(c_float),pointer,contiguous,protected::w(:,:)
  real(c_float),allocatable,private::scratch(:,:),packed(:,:,:)
  integer,private::weight_class
  integer,protected::repaired=0,certified=0
  logical,protected::calibrated=.false.,ane_preferred=.false.
  interface
    subroutine fpp_part(a,b,z)bind(c)
      import
      real(c_float),intent(in)::a(*),b(*)
      real(c_float),intent(out)::z(*)
    end subroutine
    subroutine fpp_all(a,b,z)bind(c)
      import
      real(c_float),intent(in)::a(*),b(*)
      real(c_float),intent(out)::z(*)
    end subroutine
    subroutine callback(a,b,z)bind(c)
      import
      real(c_float),intent(in)::a(*),b(*)
      real(c_float),intent(out)::z(*)
    end subroutine
  end interface
contains
  subroutine read_matrix(path,a)
    character(*),intent(in)::path
    real(c_float),intent(out)::a(:,:)
    integer(int64)bytes
    integer u
    open(newunit=u,file=path,status='old',form='unformatted',access='stream',action='read')
    inquire(unit=u,size=bytes)
    if(bytes/=size(a,kind=int64)*4)error stop 'wrong FP32 file size'
    read(u)a
    close(u)
  end subroutine

  ! Bound products and all partial sums away from FP32 overflow and subnormal range.
  ! When each factor is a multiple of 2^-55, sums are multiples of 2^-110.
  integer function domain(a)
    real(c_float),intent(in),contiguous::a(:,:)
    integer i,j,b,bad,large,notgrid
    bad=0;large=0;notgrid=0
    do j=1,size(a,2)
      !$omp simd reduction(+:bad,large,notgrid)
      do i=1,size(a,1)
        b=iand(transfer(a(i,j),0_int32),int(z'7fffffff'))
        bad=bad+merge(1,0,b>int(z'4f800000').or.(b/=0.and.b<int(z'2f800000')))
        large=large+merge(1,0,b>int(z'40800000'))
        notgrid=notgrid+merge(0,1,b==0.or.b==int(z'3e800000').or.b==int(z'3f000000'))
      end do
    end do
    domain=2
    if(notgrid==0.and.k<=512)domain=3
    if(large>0)domain=1
    if(bad>0)domain=0
  end function
  subroutine initialize(dir)
    character(*),intent(in)::dir
    real(c_float),allocatable::wt(:,:)
    integer j,u,preferred
    logical prior
    open(newunit=u,file=dir//'/placement.txt',status='old',action='read')
    read(u,*)preferred
    close(u)
    ane_preferred=preferred==1
    allocate(wt(n,k),scratch(n,na),packed(8,k,n/8))
    call read_matrix(dir//'/weights.bin',wt)
    weight_class=domain(wt)
    call omp_set_dynamic(.false.)
    call cache_prepare(dir)
    ! Core ML / Metal initialization can set a sticky overflow flag on this SDK.
    ! Restore only the previous flag around device setup. Do not mask arithmetic in kernels.
    call ieee_get_flag(ieee_overflow,prior)
    call setup_devices(dir,wt,m,na,.true.)
    call ieee_set_flag(ieee_overflow,prior)
    call shared_views(x,w,y)
    do j=1,n/8
      packed(:,:,j)=w(8*j-7:8*j,:)
    end do
    if(.not.is_contiguous(x).or..not.is_contiguous(y))error stop 'expected shared storage'
  end subroutine

  subroutine guarded_ane(first,rows,cls)
    integer,intent(in)::first,rows,cls
    integer::j,i,h,r
    integer(int32)::actual,ref
    do j=first,first+rows-1,na
      call ane_rows(x(:,j:j+na-1),y(:,j:j+na-1))
      if(cls==3)then
        ! Exact 1/16 lattice, K*2*2 <= 2048. Normalize signed zero.
        where(y(:,j:j+na-1)==0)y(:,j:j+na-1)=0.0
        certified=certified+n*na
      else
        ! A small FP16 residual does not prove the FP32 bit pattern. Re-evaluate
        ! this entire slab in the reference order and replace every differing word.
        do h=1,na,nc
          call fpp_part(x(:,j+h-1:j+h+nc-2),packed,scratch(:,h:))
        end do
        r=0
        do h=1,na
          !$omp simd reduction(+:r)
          do i=1,n
            actual=transfer(y(i,j+h-1),0_int32)
            ref=transfer(scratch(i,h),0_int32)
            if(actual/=ref)then
              y(i,j+h-1)=scratch(i,h)
              r=r+1
            end if
          end do
        end do
        repaired=repaired+r
      end if
    end do
  end subroutine
  subroutine compute(p,cls,part)
    type(layout),intent(in)::p
    integer,intent(in)::cls
    procedure(callback)::part
    integer::t,j,ngpu,nthreads
    if(p%cpu+p%gpu+p%ane/=m.or.min(p%cpu,p%gpu,p%ane)<0.or.mod(p%cpu,nc)/=0.or. &
       mod(p%gpu,16)/=0.or.mod(p%ane,na)/=0.or.(p%cpu>0.and.p%workers<1))error stop 'invalid schedule'
    repaired=0;certified=0
    if(cls==0.or.(cls<2.and.p%ane>0))then
      call fpp_all(x,w,y)
      return
    end if
    if(p%gpu==m)then
      call metal_shared(m)
      return
    end if
    ngpu=merge(1,0,p%gpu>0)
    nthreads=p%workers+ngpu+merge(1,0,p%ane>0)
    !$omp parallel num_threads(nthreads) default(shared) private(t,j)
    if(omp_get_num_threads()/=nthreads)error stop 'insufficient OpenMP workers'
    t=omp_get_thread_num()
    if(t<ngpu)then
      call metal_shared(p%gpu)
    else if(t<ngpu+p%workers)then
      do j=p%gpu+(t-ngpu)*nc+1,p%gpu+p%cpu,p%workers*nc
        call part(x(:,j:j+nc-1),packed,y(:,j:j+nc-1))
      end do
    else
      call guarded_ane(m-p%ane+1,p%ane,cls)
    end if
    !$omp end parallel
  end subroutine
  subroutine execute_plan(p,part)
    type(layout),intent(in)::p
    procedure(callback)::part
    integer cls
    cls=min(weight_class,domain(x))
    call compute(p,cls,part)
  end subroutine
  subroutine predict()
    if(.not.calibrated)error stop 'calibrate first'
    call execute_plan(best,fpp_part)
  end subroutine
  logical function same(a,b)
    real(c_float),intent(in)::a(:,:),b(:,:)
    integer j
    same=.false.
    if(any(shape(a)/=shape(b)))return
    do j=1,size(a,2)
      if(any(transfer(a(:,j),0_int32,size(a,1))/=transfer(b(:,j),0_int32,size(a,1))))return
    end do
    same=.true.
  end function
  real(real64) function median(a)
    real(real64),intent(in)::a(:)
    real(real64) b(size(a)),s
    integer i,j
    b=a
    do i=2,size(b)
      s=b(i);j=i-1
      do while(j>=1)
        if(s>=b(j))exit
        b(j+1)=b(j);j=j-1
      end do
      b(j+1)=s
    end do
    median=(b((size(b)+1)/2)+b(size(b)/2+1))/2
  end function
  subroutine tune(logfile,grid,input_class)
    integer,optional,intent(in)::input_class
    integer::category
    character(:),allocatable::cachepath
    character(64)::key
    character(160)::entry
    character(*),intent(in)::logfile
    logical,intent(in)::grid
    real(c_float),allocatable::ref(:,:)
    type(layout)::opts(cap)
    integer::i,j,r,num,idx,cls,u,c,winner
    integer(int64)::start,finish,rate,seed
    real(real64)::times(repeats,cap),med(cap)
    integer::fixes(cap)
    logical::valid(cap)
    allocate(ref(n,m))
    category=merge(3,2,grid)
    if(present(input_class))category=input_class
    ! Synthetic calibration, never consume a timed test input.
    seed=27011
    do j=1,m
      do i=1,k
        seed=mod(48271_int64*seed,2147483647_int64)
        x(i,j)=real(mod(seed,2000001_int64)-1000000,4)/1000003.0
        if(category==1)x(i,j)=8.0*x(i,j)
        if(grid.and.weight_class==3)x(i,j)=real(mod(seed,5_int64)-2,4)*0.25
      end do
    end do
    cls=min(weight_class,domain(x))
    call fpp_all(x,w,ref)
    num=0
    call offer(m,0,min(4,omp_get_thread_limit()))
    if(cls>0)then
      call offer(0,0,0)
      do i=1,6
        c=nc*merge(2**(i-1),4*(i-2),i<=4)
        call offer(c,0,min(4,c/nc))
        if(cls>=2)then
          call offer(c,na,min(3,c/nc))
          if(cls==3.and.na<=m/4)call offer(c,(m/na/2)*na,min(3,c/nc))
        end if
      end do
      if(cls>=2)call offer(0,na,0)
    end if
    cachepath=''
    if(present(input_class))then
      call cache_open([m,k,n,nc,ng,na,weight_class,category,cls,merge(1,0,ane_preferred),num, &
        omp_get_thread_limit(),omp_get_max_threads(),omp_get_num_procs(),repeats],cachepath,key,entry)
      if(len(cachepath)>0)then
        do i=1,num
          if(entry/=cache_record(key,fields(opts(i))))cycle
          ! Use the ordinary CPU reference and an independent calibration tensor.
          ! Cached bytes select only an existing schedule, never a numerical answer.
          y=-huge(1.0)
          call execute_plan(opts(i),fpp_part)
          if(.not.same(y,ref))exit
          best=opts(i);calibrated=.true.
          open(newunit=u,file=logfile,status='replace')
          write(u,'(a)')'cpu,gpu,ane,workers,valid,corrected,median_us,t1,t2,t3,t4,t5,t6,t7'
          write(u,'(4(i0,","),l1,",",i0,8(","))')best,.true.,repaired
          close(u)
          write(error_unit,'(a)')'F++ cache HIT (bitwise validated)'
          write(error_unit,*)'CPU GPU ANE workers:',best
          return
        end do
        write(error_unit,'(a)')'F++ cache MISS (full tuning)'
      end if
    end if
    call system_clock(count_rate=rate)
    valid=.true.;times=0;med=huge(1.d0);fixes=0
    do r=0,repeats
      do j=1,num
        idx=modulo(j+r-1,num)+1
        if(.not.valid(idx))cycle
        y=-huge(1.0)
        call system_clock(start)
        call execute_plan(opts(idx),fpp_part)
        call system_clock(finish)
        if(r>0)times(r,idx)=(finish-start)*1.d6/rate
        valid(idx)=same(y,ref)
        fixes(idx)=repaired
      end do
    end do
    open(newunit=u,file=logfile,status='replace')
    write(u,'(a)')'cpu,gpu,ane,workers,valid,corrected,median_us,t1,t2,t3,t4,t5,t6,t7'
    do i=1,num
      if(valid(i))med(i)=median(times(:,i))
      write(u,'(4(i0,","),l1,",",i0,8(",",f0.4))')opts(i),valid(i),fixes(i), &
        merge(med(i),-1.d0,valid(i)),times(:,i)
    end do
    close(u)
    if(.not.any(valid))error stop 'no exact candidate'
    winner=minloc(med,dim=1)
    ! Prefer fewer devices when the median difference is inside 2%.
    do i=1,num
      if(.not.valid(i).or.med(i)>1.02d0*minval(med))cycle
      if(devcount(opts(i))<devcount(opts(winner)))winner=i
    end do
    best=opts(winner);calibrated=.true.
    if(len(cachepath)>0)call cache_save(cachepath,cache_record(key,fields(best)))
    write(error_unit,*) 'CPU GPU ANE workers:',best
    write(error_unit,*) 'calibration us:',med(winner),'accepted',count(valid(:num)),'of',num
  contains
    function fields(p)result(v)
      type(layout),intent(in)::p
      integer v(4)
      v=[p%cpu,p%gpu,p%ane,p%workers]
    end function
    integer function devcount(p)
      type(layout),intent(in)::p
      devcount=count([p%cpu,p%gpu,p%ane]>0)
    end function
    subroutine offer(cpu,ane,threads)
      integer,intent(in)::cpu,ane,threads
      if(cpu+ane>m.or.(ane>0.and..not.ane_preferred))return
      if(threads+merge(1,0,cpu+ane<m)+merge(1,0,ane>0)>omp_get_thread_limit())return
      num=num+1
      opts(num)=layout(cpu,m-cpu-ane,ane,threads)
    end subroutine
  end subroutine
end module
