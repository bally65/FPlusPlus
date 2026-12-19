subroutine fpp_walsh_rows(x,n,cols)
  integer,intent(in)::n,cols
  real(8),intent(inout)::x(0:cols*n-1)
  real(8) a,b,c,d,ab,cd,amb,cmd
  integer w,p,j
  real(8) s0,s1,s2,s3,s4,s5,s6,s7,r
  w=cols
  ! Fuse three stages without changing the addition tree.
  do while(w<=cols*n/8)
    do p=0,cols*n-1,8*w
      do j=p,p+w-1
        s0=x(j+0*w)
        s1=x(j+1*w)
        s2=x(j+2*w)
        s3=x(j+3*w)
        s4=x(j+4*w)
        s5=x(j+5*w)
        s6=x(j+6*w)
        s7=x(j+7*w)
        r=s0+s1
        s1=s0-s1
        s0=r
        r=s2+s3
        s3=s2-s3
        s2=r
        r=s4+s5
        s5=s4-s5
        s4=r
        r=s6+s7
        s7=s6-s7
        s6=r
        r=s0+s2
        s2=s0-s2
        s0=r
        r=s1+s3
        s3=s1-s3
        s1=r
        r=s4+s6
        s6=s4-s6
        s4=r
        r=s5+s7
        s7=s5-s7
        s5=r
        r=s0+s4
        s4=s0-s4
        s0=r
        r=s1+s5
        s5=s1-s5
        s1=r
        r=s2+s6
        s6=s2-s6
        s2=r
        r=s3+s7
        s7=s3-s7
        s3=r
        x(j+0*w)=s0
        x(j+1*w)=s1
        x(j+2*w)=s2
        x(j+3*w)=s3
        x(j+4*w)=s4
        x(j+5*w)=s5
        x(j+6*w)=s6
        x(j+7*w)=s7
      end do
    end do
    w=8*w
  end do
  ! Fuse pairs of stages. Keep the same addition tree and operand order.
  do while(w<=cols*n/4)
    do p=0,cols*n-1,4*w
      do j=p,p+w-1
        a=x(j);b=x(j+w)
        c=x(j+2*w);d=x(j+3*w)
        ab=a+b;cd=c+d;amb=a-b;cmd=c-d
        x(j)=ab+cd
        x(j+w)=amb+cmd
        x(j+2*w)=ab-cd
        x(j+3*w)=amb-cmd
      end do
    end do
    w=4*w
  end do
  do while(w<cols*n)
    do p=0,cols*n-1,2*w
      do j=p,p+w-1
        a=x(j)
        b=x(j+w)
        x(j)=a+b
        x(j+w)=a-b
      end do
    end do
    w=2*w
  end do
end subroutine
subroutine fpp_xor_kernel(first,b,z,n,cols)
  integer,intent(in)::n,cols
  real(8),intent(in)::first(0:n-1),b(0:n*cols-1)
  real(8),intent(out)::z(0:n*cols-1)
  integer,parameter::panel=16
  integer i,j,p,w,rc
  real(8),allocatable::eig(:),work(:,:)
  real(8) inv
  allocate(eig(0:n-1),work(min(panel,cols),0:n-1),stat=rc)
  if(rc/=0)error stop "XOR product workspace allocation"
  eig(:)=first(:)
  call fpp_walsh_rows(eig,n,1)
  inv=1.0_8/real(n,8)
  do p=0,cols-1,panel
    w=min(cols-p,panel)
    do i=0,n-1
      work(:w,i)=b(i*cols+p:i*cols+p+w-1)
    end do
    if(w/=size(work,1))work(w+1:,:)=0
    call fpp_walsh_rows(work,n,size(work,1))
    do i=0,n-1
      do j=1,w
        work(j,i)=work(j,i)*eig(i)
      end do
    end do
    call fpp_walsh_rows(work,n,size(work,1))
    do i=0,n-1
      z(i*cols+p:i*cols+p+w-1)=0.0_8+work(:w,i)*inv
    end do
  end do
end subroutine
