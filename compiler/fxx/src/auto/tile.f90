! Generate a strict, output-tiled FP32 kernel as unrolled scalar Fortran for f2air.
program emit_tile
  implicit none
  integer i,j
  print '(a)','subroutine k_f32(id,x,w,y,dims) bind(c)','use iso_c_binding','implicit none',"include 'fgpu.inc'", &
    'integer(c_int),value :: id','real(c_float) :: x(0:*),w(0:*),y(0:*)','integer(c_int) :: dims(0:*)', &
    'integer(c_int) :: r,c,k,n,l','real(c_float) :: a0,a1,a2,a3,a4,a5,a6,a7,b0,b1,b2,b3'
  do i=0,7
    do j=0,3
      print '(a)','real(c_float) :: v'//s(i)//s(j)
    end do
  end do
  print '(a)','n=dims(1)','k=dims(2)','c=id*4','r=fg_gid_y()*8'
  do i=0,7
    do j=0,3
      print '(a)','v'//s(i)//s(j)//'=0'
    end do
  end do
  print '(a)','do l=0,k-1'
  do i=0,7
    print '(a)','a'//s(i)//'=x((r+'//s(i)//')*k+l)'
    if(i<4) print '(a)','b'//s(i)//'=w(l*n+c+'//s(i)//')'
  end do
  do i=0,7
    do j=0,3
      print '(a)','v'//s(i)//s(j)//'=v'//s(i)//s(j)//'+a'//s(i)//'*b'//s(j)
    end do
  end do
  print '(a)','end do'
  do i=0,7
    do j=0,3
      print '(a)','y((r+'//s(i)//')*n+c+'//s(j)//')=v'//s(i)//s(j)
    end do
  end do
  print '(a)','end subroutine'
contains
  function s(i)
    integer i
    character s
    s=achar(48+i)
  end function
end program
