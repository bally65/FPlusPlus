program check_vector
  use vectors
  implicit none
  type(vec3) :: x,y,z
  type(ivec4) :: a,b
  x%data=[1,2,3]
  y%data=[4,5,6]
  z=x+y
  if(any(z%data/=[5,7,9]))error stop 5
  a%data=[11,12,13,14]
  b=a+a
  if(any(b%data/=[22,24,26,28]))error stop 6
  print *, 'PASS derived types and overloaded vector addition'
end program
