subroutine checkpoint_store(fd,t)
  integer,intent(in)::fd
  type(fpp_store),intent(in)::t
  integer k
  write(fd)t%n,t%capacity
  if(t%n==0)return
  if(allocated(t%uv))write(fd)t%uv(1:t%n)
  ! Keep the legacy 64-bit checkpoint format for signed integers.
  if(allocated(t%iv32))then
    do k=1,t%n
      write(fd)int(t%iv32(k),8)
    end do
  end if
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
  integer(8) wide
  read(fd)n,capacity
  if(n<0.or.capacity<n.or.capacity>fpp_container_max)error stop "REPL invalid collection length"
  call store_init(t,kind);call store_reserve(t,capacity,0)
  t%n=n
  if(n==0)return
  if(allocated(t%uv))read(fd)t%uv(1:n)
  if(allocated(t%iv32))then
    do k=1,n
      read(fd)wide
      if(wide< -2147483648_8.or.wide>2147483647_8)error stop "REPL invalid i32 element"
      t%iv32(k)=int(wide,4)
    end do
  end if
  if(allocated(t%iv))read(fd)t%iv(1:n)
  if(allocated(t%rv))read(fd)t%rv(1:n)
  do k=1,n
    if(allocated(t%sv))call restore_string(fd,t%sv(k)%text)
    if(allocated(t%keys))call restore_string(fd,t%keys(k)%text)
  end do
  call store_rehash(t)
end subroutine
