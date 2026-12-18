! F++ numerical language. All user identifiers remain inside the symbol table.
module tree
  use iso_fortran_env, only: int64,real64,error_unit
  use ieee_arithmetic
  implicit none
  integer,parameter :: cap=16384, limit=268435456, maxarg=64
  type node
    character(16) :: op=''
    integer :: a=0,b=0,d(3)=0,n=1,prec=4,origin=0,depth=0
    real(real64) :: x=0
    logical :: material=.false.,live=.false.,gpu=.false.
    integer :: refs=0
  end type
  type(node) :: v(0:cap)
  integer :: nn=0,ln=0,idx=1,ns=0,nin=0,outid=0
  integer :: views(1024),nv=0,inputs(16)
  integer,parameter :: linecap=2048
  character(linecap) :: line(4096)
  character(1024) :: filename
  character(16) :: target
  logical :: library
  logical :: flow=.false.
  character(1024) :: files(64)
  integer :: owner(4096)=1,source_line(4096)=0,nfiles=0
  integer :: aux(cap)=0
  type string
    character(:),allocatable::text
  end type
  type(string) :: text_of(cap)
contains
  function str(i)result(t)
    integer,intent(in)::i
    character(:),allocatable::t
    character(32) :: b
    write(b,'(i0)')i
    t=trim(b)
  end function
  subroutine fail(msg)
    character(*),intent(in)::msg
    character(:),allocatable::path
    integer::row
    path=trim(filename);row=ln
    if(ln>0.and.ln<=ns)then
      path=trim(files(owner(ln)));row=source_line(ln)
    end if
    write(error_unit,'(a)') path//':'//str(row)//':'//str(idx)//': '//msg
    if(ln>0.and.ln<=size(line))then
      write(error_unit,'(a)')trim(line(ln))
      write(error_unit,'(a)')repeat(' ',min(linecap,max(0,idx-1)))//'^'
    end if
    stop 1
  end subroutine
  integer function add(t)result(k)
    type(node),intent(in)::t
    integer(int64) :: n
    integer :: j
    if(nn>=cap)call fail('program exceeds node limit')
    nn=nn+1;k=nn;v(k)=t;v(k)%origin=ln
    v(k)%depth=max(v(t%a)%depth,v(t%b)%depth)+1
    if(v(k)%depth>128)call fail('expression too deep')
    n=1
    do j=1,3
      n=n*max(1,t%d(j))
      if(n>limit)call fail('array exceeds element limit')
    end do
    v(k)%n=int(n)
  end function
  integer function literal(x,p)result(k)
    real(real64),intent(in)::x
    integer,intent(in)::p
    if(.not.ieee_is_finite(x))call fail('non-finite literal')
    if(p==0.and.abs(x)>2147483647.0_real64)call fail('integer exceeds compile-time range')
    k=add(node(op='const',x=x,prec=p))
  end function
  integer function whole(a,zero)result(n)
    integer,intent(in)::a
    logical,intent(in)::zero
    if(v(a)%op/='const'.or.v(a)%prec/=0)call fail('expected compile-time integer')
    n=int(v(a)%x)
    if(n<0.or.(n==0.and..not.zero))call fail('invalid size or index')
  end function
  integer function binary(op,a,b)result(k)
    integer,intent(in)::a,b
    character(*),intent(in)::op
    integer :: shape(3),p
    real(real64)::x,y,z
    shape=v(a)%d
    if(shape(1)==0)shape=v(b)%d
    if(v(b)%d(1)>0.and.any(shape/=v(b)%d))call fail('array shapes differ')
    p=max(v(a)%prec,v(b)%prec)
    if(op=='/'.and.v(b)%op=='const'.and.v(b)%x==0)call fail('division by zero')
    if(p==0)then
      x=v(a)%x;y=v(b)%x
      select case(op)
      case('+');z=x+y
      case('-');z=x-y
      case('*');z=x*y
      case('/');p=4
      case default;call fail('invalid arithmetic')
      end select
      if(p==0)then
        k=literal(z,0);return
      end if
    end if
    k=add(node(op=op,a=a,b=b,d=shape,prec=p))
  end function
  integer function builtin(name,args,m)result(k)
    character(*),intent(in)::name
    integer,intent(in)::args(:),m
    integer::a,b,j,d(3),p,r
    a=args(1);b=args(2);d=v(a)%d;p=max(4,v(a)%prec)
    select case(name)
    case('ones','zeros','arange','input','input64','reshape')
      r=merge(2,1,name=='reshape')
      if(m<r.or.m>r+2)call fail('expected one to three dimensions')
      d=0
      do j=r,m
        d(j-r+1)=whole(args(j),.false.)
      end do
      if(r==2)then
        k=add(node(op='reshape',a=a,d=d,prec=p))
        if(v(k)%n/=v(a)%n)call fail('reshape changes element count')
      else if(name=='input'.or.name=='input64')then
        if(.not.library)call fail('input requires kernel or ir mode')
        if(nin>=size(inputs))call fail('too many inputs')
        k=add(node(op='input',d=d,prec=merge(8,4,name=='input64')))
        nin=nin+1;inputs(nin)=k
      else
        k=add(node(op=name,d=d))
      end if
    case('sum','mean','dot')
      if(m/=merge(2,1,name=='dot').or.d(1)==0)call fail('expected array arguments')
      if(m==2.and.any(d/=v(b)%d))call fail('dot shapes differ')
      k=add(node(op=name,a=a,b=b,prec=max(p,v(b)%prec)))
    case('matmul')
      if(m/=2.or.d(2)==0.or.d(3)>0.or.v(b)%d(3)>0)call fail('expected matrix and matrix/vector')
      if(d(2)/=v(b)%d(1))call fail('matmul inner dimensions differ')
      k=add(node(op=name,a=a,b=b,d=[d(1),v(b)%d(2),0],prec=max(p,v(b)%prec)))
    case('rank','len','dim')
      if(m/=merge(2,1,name=='dim'))call fail('invalid argument count for '//name)
      r=count(d>0)
      if(name=='rank')then
        k=literal(real(r,real64),0)
      else
        if(r==0)call fail('expected array for '//name)
        j=0
        if(name=='dim')j=whole(b,.true.)
        if(j>=r)call fail('axis out of range')
        k=literal(real(d(j+1),real64),0)
      end if
    case('flatten','transpose','softmax','log_softmax')
      if(m/=1.or.d(1)==0)call fail('expected one array for '//name)
      r=count(d>0)
      if(name=='transpose')then
        if(r<2)call fail('transpose requires at least two axes')
        d(r-1:r)=d(r:r-1:-1)
      end if
      if(name=='flatten')then
        k=add(node(op='reshape',a=a,d=[v(a)%n,0,0],prec=p))
      else
        k=add(node(op=name,a=a,d=d,prec=p))
      end if
    case('variance','stddev','norm','argmin','argmax')
      if(m/=1.or.d(1)==0)call fail('expected one array for '//name)
      if(name=='argmin'.or.name=='argmax')p=8
      k=add(node(op=name,a=a,prec=p))
    case('min','max','atan2','hypot')
      if(m==1.and.(name=='min'.or.name=='max'))then
        if(d(1)==0)call fail('one-argument '//name//' requires an array')
        k=add(node(op=name//'val',a=a,prec=p))
      else
        if(m/=2)call fail('expected two arguments for '//name)
        if(d(1)==0)d=v(b)%d
        if(v(b)%d(1)>0.and.any(d/=v(b)%d))call fail('array shapes differ')
        k=add(node(op=name,a=a,b=b,d=d,prec=max(p,v(b)%prec)))
      end if
    case('sin','cos','tan','asin','acos','atan','sinh','cosh','log','log10','erf','sigmoid')
      if(m/=1)call fail('expected one argument for '//name)
      k=add(node(op=name,a=a,d=d,prec=p))
    case('size')
      if(m/=1)call fail('size expects one value')
      k=literal(real(v(a)%n,real64),0)
    case('sqrt','abs','relu','exp','tanh','f32','f64')
      if(m/=1)call fail('expected one argument')
      if(name=='f32')p=4
      if(name=='f64')p=8
      if(name=='f64'.and.v(a)%op=='const')then
        k=literal(v(a)%x,8)
      else
        k=add(node(op=name,a=a,d=d,prec=p))
      end if
    case default
      call fail('unknown function '//name)
    end select
  end function
end module
