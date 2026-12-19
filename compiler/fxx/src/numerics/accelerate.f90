! Optional macOS backend. No native plan address crosses the F++ boundary.
module fpp_apple_numerics
  use iso_c_binding
  use ieee_arithmetic, only: ieee_is_finite
  implicit none
  private
  public :: power2, peak_bin, blue, product, lapack, tridiag, release
  integer,parameter :: dp=c_double
  integer,parameter :: max_exp=22
  integer(c_int),parameter :: invalid_shape=1,invalid_input=2,no_memory=3,bad_pivot=4

  type,bind(c) :: split_pair
    type(c_ptr) :: realp,imagp
  end type
  type plan
    type(c_ptr) :: setup=c_null_ptr
    real(dp),pointer,contiguous :: data(:)=>null()
  end type
  type(plan),save :: plans(1:max_exp)
  interface
    subroutine lock()bind(c,name="fpp_lock_fft")
    end subroutine
    subroutine unlock()bind(c,name="fpp_unlock_fft")
    end subroutine
    function create(l,radix)bind(c,name="vDSP_create_fftsetupD")result(handle)
      import
      integer(c_size_t),value::l
      integer(c_int),value::radix
      type(c_ptr) handle
    end function
    subroutine destroy(handle)bind(c,name="vDSP_destroy_fftsetupD")
      import
      type(c_ptr),value::handle
    end subroutine
    subroutine split(z,src_stride,x,out_stride,n)bind(c,name="vDSP_ctozD")
      import
      real(dp),intent(in)::z(*)
      type(split_pair),intent(in)::x
      integer(c_intptr_t),value::src_stride,out_stride
      integer(c_size_t),value::n
    end subroutine
    subroutine join(x,src_stride,z,out_stride,n)bind(c,name="vDSP_ztocD")
      import
      type(split_pair),intent(in)::x
      real(dp),intent(out)::z(*)
      integer(c_intptr_t),value::src_stride,out_stride
      integer(c_size_t),value::n
    end subroutine
    subroutine fft(handle,data,stride,l,sign)bind(c,name="vDSP_fft_zipD")
      import
      type(c_ptr),value::handle
      type(split_pair),intent(in)::data
      integer(c_intptr_t),value::stride
      integer(c_size_t),value::l
      integer(c_int),value::sign
    end subroutine
    subroutine gemm(layout,transa,transb,m,n,k,alpha,a,lda,b,ldb,beta,c,ldc)bind(c,name="cblas_dgemm")
      import
      integer(c_int),value::layout,transa,transb,m,n,k,lda,ldb,ldc
      real(dp),value::alpha,beta
      real(dp),intent(in)::a(*),b(*)
      real(dp),intent(inout)::c(*)
    end subroutine
    integer(c_int) function gesv(n,a,ipiv,b)bind(c,name="fpp_dgesv")
      import
      integer(c_int),value::n
      integer(c_int),intent(out)::ipiv(*)
      real(dp),intent(inout)::a(*),b(*)
    end function
    integer(c_int) function ptsv(n,a,e,b)bind(c,name="fpp_dptsv")
      import
      integer(c_int),value::n
      real(dp),intent(inout)::a(*),e(*),b(*)
    end function
  end interface
contains
  ! The caller holds the mutex while acquiring and using workspace.
  subroutine prepare(n,l,scratch,rc)
    integer,intent(in)::n
    integer,intent(out)::l,rc
    type(split_pair),intent(out)::scratch
    integer stat
    rc=invalid_shape
    if(n<2.or.n>2**max_exp.or.iand(n,n-1)/=0)return
    l=trailz(n)
    associate(p=>plans(l))
      if(.not.c_associated(p%setup))then
        rc=no_memory
        allocate(p%data(0:2*n-1),stat=stat)
        if(stat/=0)return
        p%setup=create(int(l,c_size_t),0_c_int)
        if(.not.c_associated(p%setup))then
          deallocate(p%data)
          return
        end if
      end if
      scratch%realp=c_loc(p%data(0))
      scratch%imagp=c_loc(p%data(n))
    end associate
    rc=0
  end subroutine

  integer(c_int) function release()bind(c,name="fpp_fft_release")result(rc)
    integer i
    call lock()
    rc=0
    do i=1,max_exp
      if(.not.c_associated(plans(i)%setup))cycle
      call destroy(plans(i)%setup)
      deallocate(plans(i)%data)
      plans(i)%setup=c_null_ptr
      rc=rc+1
    end do
    call unlock()
  end function

  integer(c_int) function power2(z,n,inverse,y,ny)bind(c,name="fpp_vdsp64")result(rc)
    integer(c_size_t),value::n,ny
    real(dp),intent(in)::z(0:*)
    real(dp),intent(out)::y(0:*)
    integer(c_int),value::inverse
    integer m,l
    type(split_pair) workspace
    rc=invalid_shape
    if(n/=ny.or.n<2.or.n>2**(max_exp+1).or.mod(n,2_c_size_t)/=0)return
    if(inverse/=0.and.inverse/=1)return
    m=int(n/2)
    if(m==1)then
      y(0:1)=z(0:1)
      rc=0
      return
    end if
    call lock()
    call prepare(m,l,workspace,rc)
    if(rc==0)then
      call split(z,2_c_intptr_t,workspace,1_c_intptr_t,int(m,c_size_t))
      call fft(plans(l)%setup,workspace,1_c_intptr_t,int(l,c_size_t),1-2*inverse)
      call join(workspace,1_c_intptr_t,y,2_c_intptr_t,int(m,c_size_t))
      if(inverse==1)y(0:n-1)=y(0:n-1)/real(m,dp)
    end if
    call unlock()
  end function

  include 'peak.inc'
  include 'chirp.inc'
  include 'apple_solve.inc'
end module
