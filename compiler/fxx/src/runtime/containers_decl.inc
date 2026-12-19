! One packed storage allocation per element kind. Keys preserve insertion order.
type fpp_cell
  character(:),allocatable :: text
end type
type fpp_store
  integer :: group=0,element=0,n=0,capacity=0
  integer(4),allocatable :: iv32(:)
  integer(8),allocatable :: iv(:)
  integer(16),allocatable :: uv(:)
  real(8),allocatable :: rv(:)
  type(fpp_cell),allocatable :: sv(:),keys(:)
  integer,allocatable :: buckets(:)
end type
