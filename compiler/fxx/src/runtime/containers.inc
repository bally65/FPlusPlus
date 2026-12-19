subroutine store_init(store,kind)
  type(fpp_store),intent(out)::store
  integer,intent(in)::kind
  store%group=kind/10;store%element=mod(kind,10)
  if(kind>30)then
    store%group=1+(kind-31)/4;store%element=9+mod(kind-31,4)
  end if
  store%n=0;store%capacity=0
end subroutine
integer function store_bucket(store,key)result(b)
  type(fpp_store),intent(in)::store
  character(*),intent(in)::key
  integer(8)h
  integer i,n,j
  h=0;n=size(store%buckets)
  do i=1,len(key)
    h=mod(257*h+iachar(key(i:i))+1,2147483647_8)
  end do
  b=1+int(mod(h,int(n,8)))
  do i=1,n
    j=store%buckets(b)
    if(j==0)return
    if(string_order(store%keys(j)%text,key)==0)return
    b=1+mod(b,n)
  end do
  error stop "internal collection load factor"
end function
subroutine store_rehash(store)
  type(fpp_store),intent(inout)::store
  integer i,b
  if(store%group==1.or.store%capacity==0)return
  store%buckets=0
  do i=1,store%n
    b=store_bucket(store,store%keys(i)%text)
    store%buckets(b)=i
  end do
end subroutine
subroutine store_reserve(store,want,line)
  type(fpp_store),intent(inout)::store
  integer,intent(in)::want,line
  integer m,i,ios
  integer(4),allocatable::iv32(:)
  integer(8),allocatable::iv(:)
  integer(16),allocatable::uv(:)
  real(8),allocatable::rv(:)
  type(fpp_cell),allocatable::sv(:)
  if(want<=store%capacity)return
  if(want>fpp_container_max)call fpp_error("collection item limit",line)
  m=min(fpp_container_max,max(8,want,2*store%capacity))
  select case(store%element)
  case(3)
    allocate(iv32(m),stat=ios)
    if(ios/=0)call fpp_error("i32 list allocation",line)
    if(store%n>0)iv32(:store%n)=store%iv32(:store%n)
    call move_alloc(iv32,store%iv32)
  case(1,2,4)
    allocate(iv(m),stat=ios)
    if(ios/=0)call fpp_error("integer list allocation",line)
    if(store%n>0)iv(:store%n)=store%iv(:store%n)
    call move_alloc(iv,store%iv)
  case(9:12)
    allocate(uv(m),stat=ios)
    if(ios/=0)call fpp_error("unsigned list allocation",line)
    if(store%n>0)uv(:store%n)=store%uv(:store%n)
    call move_alloc(uv,store%uv)
  case(5:6)
    allocate(rv(m),stat=ios)
    if(ios/=0)call fpp_error("real list allocation",line)
    if(store%n>0)rv(:store%n)=store%rv(:store%n)
    call move_alloc(rv,store%rv)
  case(7:8)
    allocate(sv(m),stat=ios)
    if(ios/=0)call fpp_error("string list allocation",line)
    do i=1,store%n
      call move_alloc(store%sv(i)%text,sv(i)%text)
    end do
    call move_alloc(sv,store%sv)
  end select
  if(store%group/=1)then
    if(allocated(store%buckets))deallocate(store%buckets)
    allocate(sv(m),store%buckets(2*m+1),stat=ios)
    if(ios/=0)call fpp_error("key storage allocation",line)
    do i=1,store%n
      call move_alloc(store%keys(i)%text,sv(i)%text)
    end do
    call move_alloc(sv,store%keys)
  end if
  store%capacity=m
  call store_rehash(store)
end subroutine
subroutine store_copy(a,b,line)
  type(fpp_store),intent(in)::a
  type(fpp_store),intent(out)::b
  integer,intent(in)::line
  integer i
  call store_init(b,merge(31+(a%group-1)*4+a%element-9,10*a%group+a%element,a%element>8))
  call store_reserve(b,a%n,line)
  b%n=a%n
  do i=1,a%n
    if(allocated(a%uv))b%uv(i)=a%uv(i)
    if(allocated(a%iv32))b%iv32(i)=a%iv32(i)
    if(allocated(a%iv))b%iv(i)=a%iv(i)
    if(allocated(a%rv))b%rv(i)=a%rv(i)
    if(allocated(a%sv))b%sv(i)%text=a%sv(i)%text
    if(allocated(a%keys))b%keys(i)%text=a%keys(i)%text
  end do
  call store_rehash(b)
end subroutine
integer function store_find(store,key)result(slot)
  type(fpp_store),intent(in)::store
  character(*),intent(in)::key
  slot=0
  if(store%n>0)slot=store%buckets(store_bucket(store,key))
end function
integer function store_require(store,key,line)result(slot)
  type(fpp_store),intent(in)::store
  character(*),intent(in)::key
  integer,intent(in)::line
  slot=store_find(store,key)
  if(slot==0)call fpp_error("missing dictionary key",line)
end function
integer function store_index(store,index0,line)result(slot)
  type(fpp_store),intent(in)::store
  integer(8),intent(in)::index0
  integer,intent(in)::line
  integer(8)k
  k=index0
  if(k<0)k=k+store%n
  if(k<0.or.k>=store%n)call fpp_error("collection index out of bounds",line)
  slot=int(k)+1
end function
subroutine store_insert(store,key,slot,line)
  type(fpp_store),intent(inout)::store
  character(*),intent(in)::key
  integer,intent(out)::slot
  integer,intent(in)::line
  integer b
  slot=store_find(store,key)
  if(slot/=0)return
  call store_reserve(store,store%n+1,line)
  b=store_bucket(store,key)
  store%n=store%n+1;slot=store%n
  store%keys(slot)%text=key;store%buckets(b)=slot
end subroutine
subroutine store_erase(store,slot)
  type(fpp_store),intent(inout)::store
  integer,intent(in)::slot
  integer i,n
  if(slot==0)return
  n=store%n
  do i=slot,n-1
    if(allocated(store%uv))store%uv(i)=store%uv(i+1)
    if(allocated(store%iv32))store%iv32(i)=store%iv32(i+1)
    if(allocated(store%iv))store%iv(i)=store%iv(i+1)
    if(allocated(store%rv))store%rv(i)=store%rv(i+1)
    if(allocated(store%sv))call move_alloc(store%sv(i+1)%text,store%sv(i)%text)
    if(allocated(store%keys))call move_alloc(store%keys(i+1)%text,store%keys(i)%text)
  end do
  if(allocated(store%sv))then
    if(allocated(store%sv(n)%text))deallocate(store%sv(n)%text)
  end if
  if(allocated(store%keys))then
    if(allocated(store%keys(n)%text))deallocate(store%keys(n)%text)
  end if
  store%n=n-1
  call store_rehash(store)
end subroutine
