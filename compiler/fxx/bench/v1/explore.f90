program explore
  use iso_c_binding
  use iso_fortran_env,only:int64
  implicit none
  interface
    function lookup(handle,symbol)bind(c,name='dlsym')
      import
      type(c_ptr),value::handle
      character(kind=c_char),intent(in)::symbol(*)
      type(c_funptr)::lookup
    end function
    subroutine tile(a,b,c)bind(c)
      import
      type(c_ptr),value::a,b,c
    end subroutine
  end interface
  procedure(tile),pointer::run
  type(c_ptr)::handle,left,right,result
  type(c_funptr)::sym
  real(c_float),target::a(128,128),b(128,128),z(128,128),x(128,128)
  real(c_double),target::ad(96,96),bd(96,96),zd(96,96),xd(96,96)
  integer::p,i,j,r,w,k,l,t
  integer(int64)::hz,start,finish
  real(c_double)::samples(7),value
  character(32)::name
  handle=transfer(-2_c_intptr_t,handle)
  call system_clock(count_rate=hz)
  do p=4,8,4
    if(p==4)then
      do j=1,128
        do i=1,128
          k=(j-1)*128+i-1
          a(i,j)=real(mod(k,23))/11;b(i,j)=real(mod(k,11))/9
        end do
      end do
      x=0
      do j=1,128
        do k=1,128
          x(:,j)=x(:,j)+a(k,j)*b(:,k)
        end do
      end do
      left=c_loc(a);right=c_loc(b);result=c_loc(z)
    else
      do j=1,96
        do i=1,96
          k=(j-1)*96+i-1
          ad(i,j)=real(mod(k,23),8)/11;bd(i,j)=real(mod(k,11),8)/9
        end do
      end do
      xd=0
      do j=1,96
        do k=1,96
          xd(:,j)=xd(:,j)+ad(k,j)*bd(:,k)
        end do
      end do
      left=c_loc(ad);right=c_loc(bd);result=c_loc(zd)
    end if
    do i=0,3
      r=2**i
      do j=2,5
        w=2**j
        if(r*w>128)cycle
        write(name,'("k",i0,"_",i0,"_",i0)')p,r,w
        sym=lookup(handle,trim(name)//c_null_char)
        if(.not.c_associated(sym))error stop 'missing tile'
        call c_f_procpointer(sym,run)
        call run(left,right,result)
        if(p==4)then
          if(any(z/=x))error stop 'FP32 tile mismatch'
        else
          if(any(zd/=xd))error stop 'FP64 tile mismatch'
        end if
        do k=1,7
          call system_clock(start)
          do l=1,30
            call run(left,right,result)
          end do
          call system_clock(finish)
          value=(finish-start)*1.e6_c_double/hz/30
          t=k
          do while(t>1)
            if(samples(t-1)<=value)exit
            samples(t)=samples(t-1);t=t-1
          end do
          samples(t)=value
        end do
        print '(a,1x,f0.3)',trim(name),samples(4)
      end do
    end do
  end do
end program
