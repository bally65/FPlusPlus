! Stdio framing for the F++ language server. Do not mix Fortran formatted
! output with the byte protocol on file descriptor 1.
module fpp_rpc_io
  use iso_c_binding
  implicit none
  character(kind=c_char,len=:),allocatable,target,save::message
  interface
    integer(c_int) function get_byte() bind(c,name="getchar")
      import
    end function
    integer(c_int) function put_byte(ch) bind(c,name="putchar")
      import
      integer(c_int),value :: ch
    end function
    integer(c_int) function flush_out(stream)bind(c,name="fflush")
      import
      type(c_ptr),value::stream
    end function
  end interface
contains
  type(c_ptr) function receive() bind(c,name="fpp_rpc_receive")
    character(4096) header
    integer i,j,n,length,rc,c,count,colon
    logical bad
    length=-1;count=0
    message=c_null_char
    receive=c_loc(message)
    do
      header='';n=0
      do
        c=get_byte()
        if(c<0)return
        count=count+1
        if(count>16384.or.c==0)return
        if(c==10)exit
        if(c==13)cycle
        if(n==len(header))return
        n=n+1
        if(c>=65.and.c<=90)c=c+32
        header(n:n)=achar(c)
      end do
      if(n==0)exit
      colon=index(header,':')
      if(colon<2)return
      if(header(:colon-1)=='content-length')then
        if(length/=-1)return
        header=adjustl(header(colon+1:))
        j=len_trim(header)
        if(j<1.or.j>8)return
        if(verify(header(:j),'0123456789')/=0)return
        read(header(:j),*,iostat=rc)length
        if(rc/=0)return
      end if
    end do
    if(length<0.or.length>8388608)return
    deallocate(message)
    allocate(character(len=length+1)::message)
    bad=length==0
    do i=1,length
      c=get_byte()
      if(c<0)then
        message=c_null_char;receive=c_loc(message)
        return
      end if
      if(c==0)bad=.true.
      message(i:i)=achar(c)
    end do
    message(length+1:length+1)=c_null_char
    if(bad)message='?'//c_null_char
    receive=c_loc(message)
  end function

  integer(c_int) function send(buf,n)bind(c,name="fpp_rpc_send")
    character(c_char),intent(in)::buf(*)
    integer(c_size_t),value::n
    integer i
    character(64) header
    send=-1
    if(n<1.or.n>67108864)return
    write(header,'(a,i0,a)')'Content-Length: ',n,achar(13)//achar(10)//achar(13)//achar(10)
    do i=1,len_trim(header)
      if(put_byte(iachar(header(i:i)))<0)return
    end do
    do i=1,int(n)
      if(put_byte(iachar(buf(i)))<0)return
    end do
    send=flush_out(c_null_ptr)
  end function
end module
