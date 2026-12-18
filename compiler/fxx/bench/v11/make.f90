program sample
 use iso_fortran_env,only:int64,real32
 implicit none
 integer(int64)::seed
 integer::m,k,n
 character(1024)::prefix
 seed=317
 call get_command_argument(1,prefix)
 read(*,*)m,k,n
 call make('.weights',n*k)
 call make('.input',m*k)
contains
 subroutine make(suffix,length)
 character(*),intent(in)::suffix
 integer,intent(in)::length
 integer::j,u
 real(real32),allocatable::v(:)
 allocate(v(length))
 do j=1,length
   seed=mod(48271_int64*seed,2147483647_int64)
   v(j)=real(mod(seed,3_int64)-1,real32)
 end do
 open(newunit=u,file=trim(prefix)//suffix,status='replace',form='unformatted',access='stream')
 write(u)v
 close(u)
 end subroutine
end program
