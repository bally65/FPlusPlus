program map_test
 use iso_c_binding
 use iso_fortran_env,only:int32,int64
 implicit none
 include 'size.inc'
 interface
   subroutine fplus(x,y,z)bind(c)
     import
     real(rk),intent(in)::x(*),y(*)
     real(rk),intent(out)::z(*)
   end subroutine
 end interface
 real(rk)::x(n),y(n),z(n+1),expect(n)
 integer::j
 do j=1,n
    x(j)=real(mod(j*71,131)-65,rk)/113
    y(j)=real(mod(j*13,91)-45,rk)/137
 end do
 z=-1000
 call fplus(x,y,z)
 expect=max(0.0_rk,1.25_rk*x-.75_rk*y+.125_rk)
 if(any(transfer(z(:n),0_int32,n*rk/4)/=transfer(expect,0_int32,n*rk/4)))error stop 'map mismatch'
 if(z(n+1)/=-1000)error stop 'store crossed end'
 print *, 'PASS bytes/elements',rk,n
end program
