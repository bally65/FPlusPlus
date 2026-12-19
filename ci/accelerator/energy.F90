! Compiled with the verbatim reuse_work module and pinned Fortran CUDA driver.
! One device, one process. No model or input data are read from the user.
program energy_trials
  use reuse_work
  use iso_fortran_env,only:output_unit
  use fpp_cuda,only:with_primary_context
  implicit none
  interface
    integer(c_int) function nv_init()bind(c,name="nvmlInit_v2")
      import
    end function
    integer(c_int) function nv_end()bind(c,name="nvmlShutdown")
      import
    end function
    integer(c_int) function nv_device(index,dev)bind(c,name="nvmlDeviceGetHandleByIndex_v2")
      import
      integer(c_int),value :: index
      type(c_ptr) :: dev
    end function
    integer(c_int) function nv_energy(dev,counter)bind(c,name="nvmlDeviceGetTotalEnergyConsumption")
      import
      type(c_ptr),value :: dev
      integer(c_int64_t) :: counter
    end function
    integer(c_int) function nv_power(dev,counter)bind(c,name="nvmlDeviceGetPowerUsage")
      import
      type(c_ptr),value :: dev
      integer(c_int) :: counter
    end function
  end interface
  integer(c_int64_t) :: start,finish,hz,e0,e1
  integer(c_int) :: p0,p1,rc
  integer,parameter :: block_sizes(3)=[64,128,256]
  integer i,trial,slot,mode,rep,errors,stat
  type(c_ptr) gpu
  character(4096) folder
  character(n) classes
  call get_command_argument(1,folder,status=stat)
  if(stat/=0.or.len_trim(folder)<1.or.len_trim(folder)>4000)error stop "invalid PTX directory"
  do i=1,3
    files(i)=trim(folder)//"/layer"//achar(48+i)//".ptx"
  end do
  call prepare()
  if(nv_init()/=0)error stop "NVML initialization"
  if(nv_device(0_c_int,gpu)/=0)error stop "NVML device"
  if(.not.c_associated(gpu))error stop "NVML handle"
  call system_clock(start,hz)
  if(hz<=0)error stop "monotonic clock unavailable"
  ! The warmup exercises every layer. The order rotates over three widths.
  do trial=0,9
    width=block_sizes(1+mod(max(0,trial-1),3))
    do slot=1,merge(1,3,trial==0)
      mode=mod(slot-1+(trial-1)/3,3)
      if(trial==0)mode=2
      requests=merge(1,n/batch,mode==2)
      chunk=n/requests
      do rep=1,merge(1,3,trial==0)
        h1=-133.25;h2=-133.25;scores=-133.25;inner=0
        if(nv_power(gpu,p0)/=0)p0=-1
        if(nv_energy(gpu,e0)/=0)e0=-1
        call system_clock(start)
        if(mode==1)then
          rc=with_primary_context(0_c_int,run_requests)
        else
          rc=run_requests()
        end if
        call system_clock(finish)
        if(nv_energy(gpu,e1)/=0)e1=-1
        if(nv_power(gpu,p1)/=0)p1=-1
        if(rc/=0.or.finish<=start.or.inner<=0.or.finish-start<inner)error stop "invalid CUDA trial"
        errors=differences(r1,h1)+differences(r2,h2)+differences(r3,scores)
        if(errors/=0)error stop "FP32 result mismatch"
        do i=1,n
          classes(i:i)=achar(47+maxloc(scores(:,i),dim=1))
        end do
        print '(a,15(1x,i0))',"ENERGY",trial,slot,mode,width,rep,requests,start,finish,inner,hz,e0,e1,p0,p1,errors
        print '(a)',"CLASSES "//classes
        flush(output_unit)
      end do
    end do
  end do
  if(nv_end()/=0)error stop "NVML shutdown"
end program
