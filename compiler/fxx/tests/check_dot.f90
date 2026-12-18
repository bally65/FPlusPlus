program check_dot
  use vector_math
  implicit none
  integer(c_int32_t) :: a(128),b(128),ref
  integer :: i
  a = [(mod(i,17)-8,i=1,128)]
  b = [(mod(i,7)-3,i=1,128)]
  ref=sum(a*b)
  if(dot(a,b)/=ref)error stop 1
  if(dot(real(a,c_float),real(b,c_float))/=real(ref,c_float))error stop 2
  if(dot(real(a,c_double),real(b,c_double))/=real(ref,c_double))error stop 3
  if(dot32x64(real(a(:64),c_float),real(b(:64),c_float))/=real(sum(a(:64)*b(:64)),c_float))error stop 4
  print *, 'PASS generic dot (i32/f32/f64) and explicit width 64'
end program
