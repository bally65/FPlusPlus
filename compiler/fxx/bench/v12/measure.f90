program benchmark
  use adaptive
  implicit none
  procedure(callback),bind(c)::cpp16,blas
  character(4096)::dir,base,arg
  character(16),parameter::names(*)=[character(16)::'auto','cpp_same','cpp_one','cpp_four','gpu','blas','forced_three']
  integer,parameter::order(7)=[0,1,6,2,5,3,4]
  integer::i,j,r,u,l,z,bad,id,grid
  integer(int64)::seed,rate,t0,t1
  type(c_ptr)::pool
  type(layout)::forced
  real(c_float),allocatable::ref(:,:),xx(:,:),yy(:,:)
  real(c_float)::err
  real(real64)::us
  call get_command_argument(1,dir);call get_command_argument(2,base)
  call get_command_argument(3,arg);read(arg,*)id
  call get_command_argument(4,arg);read(arg,*)grid
  allocate(ref(n,m),xx(k,m),yy(n,m))
  call system_clock(t0,rate)
  pool=pushpool()
  call initialize(trim(dir))
  call system_clock(t1)
  write(error_unit,'(a,f0.3)')'setup_ms=',(t1-t0)*1.d3/rate
  t0=t1
  call tune(trim(base)//'.tune.csv',grid==1)
  call system_clock(t1)
  write(error_unit,'(a,f0.3)')'tuning_ms=',(t1-t0)*1.d3/rate
  forced=layout(nc,m-nc-na,na,1)
  seed=73103+7919*id
  open(newunit=u,file=trim(base)//'.csv',status='replace')
  write(u,'(a)')'round,method,us,mismatches,max_abs,repairs,certified'
  do r=-1,21
    ! New values on every round. Calibration has its own seed. Identical input for all paths.
    do j=1,m
      do i=1,k
        seed=mod(48271_int64*seed,2147483647_int64)
        x(i,j)=real(mod(seed,2000001_int64)-1000000,4)/1000003.0
        if(grid==1)x(i,j)=real(mod(seed,5_int64)-2,4)*0.25
      end do
    end do
    call fpp_all(x,w,ref)
    do j=1,7
      l=modulo(order(merge(j,8-j,modulo(r-1,14)<7))+r-1,7)+1
      y=-huge(1.0)
      call system_clock(t0)
      select case(l)
      case(1)
        call predict()
      case(2)
        call execute_plan(best,cpp16)
      case(3)
        call compute(layout(m,0,0,1),2,cpp16)
      case(4)
        call compute(layout(m,0,0,4),2,cpp16)
      case(5)
        call execute_plan(layout(0,m,0,0),fpp_part)
      case(6)
        call blas(x,w,y)
      case(7)
        call execute_plan(forced,fpp_part)
      end select
      call system_clock(t1)
      us=(t1-t0)*1.d6/rate
      bad=0
      do z=1,m
        bad=bad+count(transfer(ref(:,z),0_int32,n)/=transfer(y(:,z),0_int32,n))
      end do
      err=maxval(abs(y-ref))
      if(r>0)write(u,'(i0,",",a,",",f0.6,",",i0,",",es15.7,2(",",i0))')r,trim(names(l)),us,bad,err, &
        merge(repaired,0,l/=6),merge(certified,0,l/=6)
      if(l/=6.and.bad/=0)then
         write(error_unit,*)r,trim(names(l)),bad,err
         error stop 'bit mismatch'
      end if
    end do
  end do
  close(u)
  ! Pair the same FP32 GPU kernel with/without explicit boundary copies.
  xx=x
  open(newunit=u,file=trim(base)//'.copy.csv',status='replace')
  write(u,'(a)')'round,explicit_copy,us'
  do r=-1,21
    do j=0,1
      l=modulo(j+r,2)
      call system_clock(t0)
      if(l==1)x=xx
      call metal_shared(m)
      if(l==1)yy=y
      call system_clock(t1)
      if(l==1)then
        if(.not.same(yy,ref))error stop 'copy mismatch'
      else
        if(.not.same(y,ref))error stop 'shared mismatch'
      end if
      if(r>0)write(u,'(i0,",",i0,",",f0.6)')r,l,(t1-t0)*1.d6/rate
    end do
  end do
  close(u)
  call poppool(pool)
  write(error_unit,'(a)')'PASS 21 rounds, exact CPU / GPU / corrected Core ML'
end program
