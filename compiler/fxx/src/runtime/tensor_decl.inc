! Runtime shapes are stored in row-major order. Each material value owns one buffer.
type fpp_tensor
  integer,allocatable :: dims(:)
  real(4),allocatable :: x4(:)
  real(8),allocatable :: x8(:)
end type
type fpp_layout
  integer,allocatable :: dims(:),sa(:),sb(:)
end type
