subroutine checkpoint_store(fd,t)
  integer,intent(in)::fd
  type(fpp_store),intent(in)::t
  integer k
  write(fd)t%n,t%capacity
  if(t%n==0)return
  if(allocated(t%uv))write(fd)t%uv(1:t%n)
  if(allocated(t%iv))write(fd)t%iv(1:t%n)
  if(allocated(t%rv))write(fd)t%rv(1:t%n)
  do k=1,t%n
    if(allocated(t%sv))call checkpoint_string(fd,t%sv(k)%text)
    if(allocated(t%keys))call checkpoint_string(fd,t%keys(k)%text)
  end do
end subroutine
subroutine restore_store(fd,t,kind)
  integer,intent(in)::fd,kind
  type(fpp_store),intent(out)::t
  integer k,n,capacity
  read(fd)n,capacity
  if(n<0.or.capacity<n.or.capacity>fpp_container_max)error stop "REPL invalid collection length"
  call store_init(t,kind);call store_reserve(t,capacity,0)
  t%n=n
  if(n==0)return
  if(allocated(t%uv))read(fd)t%uv(1:n)
  if(allocated(t%iv))read(fd)t%iv(1:n)
  if(allocated(t%rv))read(fd)t%rv(1:n)
  do k=1,n
    if(allocated(t%sv))call restore_string(fd,t%sv(k)%text)
    if(allocated(t%keys))call restore_string(fd,t%keys(k)%text)
  end do
  call store_rehash(t)
end subroutine
