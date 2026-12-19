! Minimal 64-bit ISO C binding for the OpenCL 1.2 validation host.
module fpp_cl_api
  use iso_c_binding
  implicit none
  interface
    function cl_Platforms(count,vector,size) &
        bind(c,name="clGetPlatformIDs") result(answer)
      import
      integer(c_int),value :: count
      type(c_ptr),value :: vector,size
      integer(c_int) :: answer
    end function
    function cl_Devices(platform,mode,count,vector,size) &
        bind(c,name="clGetDeviceIDs") result(answer)
      import
      integer(c_int),value :: count
      type(c_ptr),value :: platform,vector,size
      integer(c_int64_t),value :: mode
      integer(c_int) :: answer
    end function
    function cl_DeviceInfo(device,param,bytes,data,size) &
        bind(c,name="clGetDeviceInfo") result(answer)
      import
      integer(c_int),value :: param
      type(c_ptr),value :: device,data,size
      integer(c_size_t),value :: bytes
      integer(c_int) :: answer
    end function
    function cl_Context(attrs,count,devices,cb,data,rc) &
        bind(c,name="clCreateContext") result(answer)
      import
      integer(c_int),value :: count
      type(c_ptr),value :: attrs,devices,data,rc
      type(c_funptr),value :: cb
      type(c_ptr) :: answer
    end function
    function cl_Queue(context,device,mode,rc) &
        bind(c,name="clCreateCommandQueue") result(answer)
      import
      type(c_ptr),value :: context,device,rc
      integer(c_int64_t),value :: mode
      type(c_ptr) :: answer
    end function
    function cl_Storage(context,flags,bytes,host,rc) &
        bind(c,name="clCreateBuffer") result(answer)
      import
      type(c_ptr),value :: context,host,rc
      integer(c_size_t),value :: bytes
      integer(c_int64_t),value :: flags
      type(c_ptr) :: answer
    end function
    function cl_ProgramSource(context,count,strings,lengths,rc) &
        bind(c,name="clCreateProgramWithSource") result(answer)
      import
      integer(c_int),value :: count
      type(c_ptr),value :: context,strings,lengths,rc
      type(c_ptr) :: answer
    end function
    function cl_Compile(program,count,devices,options,cb,data) &
        bind(c,name="clBuildProgram") result(answer)
      import
      integer(c_int),value :: count
      type(c_ptr),value :: program,devices,options,data
      type(c_funptr),value :: cb
      integer(c_int) :: answer
    end function
    function cl_CompileInfo(program,device,key,bytes,data,size) &
        bind(c,name="clGetProgramBuildInfo") result(answer)
      import
      integer(c_int),value :: key
      type(c_ptr),value :: program,device,data,size
      integer(c_size_t),value :: bytes
      integer(c_int) :: answer
    end function
    function cl_Kernel(program,name,rc) &
        bind(c,name="clCreateKernel") result(answer)
      import
      type(c_ptr),value :: program,name,rc
      type(c_ptr) :: answer
    end function
    function cl_KernelArg(kernel,pos,bytes,item) &
        bind(c,name="clSetKernelArg") result(answer)
      import
      integer(c_int),value :: pos
      type(c_ptr),value :: kernel,item
      integer(c_size_t),value :: bytes
      integer(c_int) :: answer
    end function
    function cl_Write(queue,buffer,blocking,offset,bytes,host,waits,dependencies,event) &
        bind(c,name="clEnqueueWriteBuffer") result(answer)
      import
      integer(c_int),value :: blocking,waits
      type(c_ptr),value :: queue,buffer,host,dependencies,event
      integer(c_size_t),value :: offset,bytes
      integer(c_int) :: answer
    end function
    function cl_Read(queue,buffer,blocking,offset,bytes,host,waits,dependencies,event) &
        bind(c,name="clEnqueueReadBuffer") result(answer)
      import
      integer(c_int),value :: blocking,waits
      type(c_ptr),value :: queue,buffer,host,dependencies,event
      integer(c_size_t),value :: offset,bytes
      integer(c_int) :: answer
    end function
    function cl_Launch(queue,kernel,ndim,offset,work,group,waits,dependencies,event) &
        bind(c,name="clEnqueueNDRangeKernel") result(answer)
      import
      integer(c_int),value :: ndim,waits
      type(c_ptr),value :: queue,kernel,offset,work,group,dependencies,event
      integer(c_int) :: answer
    end function
    function cl_Finish(queue) &
        bind(c,name="clFinish") result(answer)
      import
      type(c_ptr),value :: queue
      integer(c_int) :: answer
    end function
    function cl_Profile(event,param,bytes,output,size) &
        bind(c,name="clGetEventProfilingInfo") result(answer)
      import
      integer(c_int),value :: param
      type(c_ptr),value :: event,output,size
      integer(c_size_t),value :: bytes
      integer(c_int) :: answer
    end function
    function cl_KernelInfo(kernel,device,key,bytes,data,size) &
        bind(c,name="clGetKernelWorkGroupInfo") result(answer)
      import
      type(c_ptr),value :: kernel,device,data,size
      integer(c_int),value :: key
      integer(c_size_t),value :: bytes
      integer(c_int) :: answer
    end function
    function cl_ReleaseEvent(event) &
        bind(c,name="clReleaseEvent") result(answer)
      import
      type(c_ptr),value :: event
      integer(c_int) :: answer
    end function
    function cl_ReleaseMem(memory) &
        bind(c,name="clReleaseMemObject") result(answer)
      import
      type(c_ptr),value :: memory
      integer(c_int) :: answer
    end function
    function cl_ReleaseKernel(kernel) &
        bind(c,name="clReleaseKernel") result(answer)
      import
      type(c_ptr),value :: kernel
      integer(c_int) :: answer
    end function
    function cl_ReleaseProgram(program) &
        bind(c,name="clReleaseProgram") result(answer)
      import
      type(c_ptr),value :: program
      integer(c_int) :: answer
    end function
    function cl_ReleaseQueue(queue) &
        bind(c,name="clReleaseCommandQueue") result(answer)
      import
      type(c_ptr),value :: queue
      integer(c_int) :: answer
    end function
    function cl_ReleaseContext(context) &
        bind(c,name="clReleaseContext") result(answer)
      import
      type(c_ptr),value :: context
      integer(c_int) :: answer
    end function
  end interface
end module
