! F++ numerical language. All user identifiers remain inside the symbol table.
module tree
  use iso_fortran_env, only: int64,real64,error_unit
  implicit none
  integer,parameter::text_kind=-1,bytes_kind=-2,ptr_kind=-3
  logical::m1_profile=.false.
  logical::uses_ffi=.false.,export_module=.false.
  integer,parameter::elem_type(12)=[1,2,4,8,0,0,text_kind,bytes_kind,17,18,20,24]
  integer,parameter::elem_prec(12)=[8,8,8,8,4,8,8,8,8,8,8,8]
  integer,parameter :: symbol_width=512
  integer :: maxarg,max_rank,text_cap,container_cap,max_identifier,max_fields,max_params,max_power
  logical::system_mode=.false.,flang_arm_abi=.false.,borrow_check=.false.
  logical :: separate=.false.
  logical :: deny_unsafe=.false.,array_preview=.false.,stable_output=.false.
  logical :: checking=.false.,auditing=.false.,session=.false.,save_frame=.false.,sme_host=.false.
  integer,allocatable::sme_src(:),sme_code(:)
  type frame_info
    integer,allocatable :: ids(:)
    character(symbol_width),allocatable :: names(:)
  end type
  type(frame_info) prev_frame,next_frame
  integer::past_nodes=0,frame_id=0,inspect_mode=0
  integer :: cap,limit,max_steps,max_lines,linecap,max_nesting,max_modules,unroll_limit
  integer,parameter :: record_key=-1000,tensor_key=-100000000
  logical::use_dense_leaf(4:8)=.false.
  logical::uses_tensor=.false.,use_seven(4:8)=.false.,use_balance(4:8)=.false.
  type record_spec
    character(symbol_width)::name=''
    character(symbol_width),allocatable::fields(:)
    logical::interop=.false.,observation=.false.
    logical::enumeration=.false.,contract=.false.,callable=.false.,bound=.false.,is_result=.false.
    integer,allocatable::arg_ty(:),arg_prec(:)
    integer::n=0
    integer,allocatable::ty(:),prec(:)
  end type
  type(record_spec),allocatable :: records(:)
  integer :: nrecords=0
  type procedure_spec
    character(symbol_width)::name=''
    logical::foreign=.false.,exposed=.false.,sub=.false.
    character(255)::symbol=""
    integer::fn_id=0,header=0,argc=0,retval=0,first=0,last=0,like_arg=0
    integer,allocatable::params(:),ty(:),prec(:)
  end type
  integer::nproc=0,main_end=0,max_recursion,max_specializations
  type(procedure_spec),allocatable::procs(:)
  type node
    character(16) :: op=''
    integer :: a=0,b=0,n=1,prec=4,origin=0,depth=0
    integer,allocatable :: d(:),stride(:)
    integer :: ty=0  ! 0 numeric, positive = fixed signed integer width in bytes
    integer(16) :: ival=0
    real(real64) :: x=0
    logical :: material=.false.,live=.false.,gpu=.false.
    integer :: refs=0,cleanup_end=0
  end type
  type(node),allocatable :: v(:)
  integer :: nn=0,ln=0,idx=1,ns=0,nin=0,outid=0
  integer,allocatable :: views(:)
  integer :: nv=0
  integer,allocatable :: inputs(:)
  character(1024) :: filename
  character(16) :: target
  logical :: watchpoints=.false.,profiling=.false.
  character(1200) :: focus_point=''
  integer :: focus_unit=0
  logical :: library
  logical :: flow=.false.
  character(1024),allocatable :: files(:)
  integer,allocatable :: owner(:),source_line(:),aux(:)
  integer :: nfiles=0
  type string
    character(:),allocatable::text
  end type
  type(string),allocatable :: text_of(:),line(:)
contains
  include 'storage.inc'
  include 'shapes.inc'
  include 'tensor_nodes.inc'
  include 'integers.inc'
  include 'text_nodes.inc'
  include 'container_nodes.inc'
  include 'type_names.inc'
  logical function is_record(k)
    integer,intent(in)::k
    is_record=v(k)%ty<record_key.and.v(k)%ty>tensor_key
  end function
  function str(i)result(t)
    integer,intent(in)::i
    character(:),allocatable::t
    character(32) :: b
    write(b,'(i0)')i
    t=trim(b)
  end function
  include 'diagnostics.inc'
  logical function is_result_node(k)result(ok)
    integer,intent(in)::k
    ok=.false.
    if(k<1)return
    if(.not.is_record(k))return
    ok=records(record_key-v(k)%ty)%is_result
  end function

  integer function add(t)result(k)
    type(node),intent(in)::t
    integer(int64) :: n
    integer :: j
    type(node) saved
    k=nn+1
    if(nn>=ubound(v,1))then
      ! Constructor arguments may reference the arena that is about to move.
      saved=t
      call grow_graph()
      v(k)=saved
    else
      v(k)=t
    end if
    nn=k;v(k)%origin=ln
    if(v(k)%ty<=tensor_key)uses_tensor=.true.
    if(.not.allocated(v(k)%d))v(k)%d=[0,0,0]
    if(count(v(k)%d>0)>max_rank)call fail('rank exceeds FPP_MAX_RANK='//str(max_rank))
    v(k)%depth=max(v(v(k)%a)%depth,v(v(k)%b)%depth)+1
    if(v(k)%op=='item')v(k)%depth=v(k)%depth-1
    n=1
    do j=1,size(v(k)%d)
      n=n*max(1,v(k)%d(j))
      if(n>limit)call fail('array exceeds element limit (FPP_MAX_ELEMENTS='//str(limit)//')')
    end do
    v(k)%n=int(n)
  end function
  integer function literal(x,p)result(k)
    real(real64),intent(in)::x
    integer,intent(in)::p
    if(ibits(transfer(x,0_int64),52,11)==2047)call fail('non-finite literal')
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
    integer :: p,lhs,rhs
    integer,allocatable :: shape(:)
    real(real64)::x,y,z
    if(is_dynamic(a).or.is_dynamic(b))then
      k=runtime_binary(op,a,b);return
    end if
    if(v(a)%ty==ptr_kind.or.v(b)%ty==ptr_kind)call fail('arithmetic on a pointer')
    if(is_record(a).or.is_record(b))call fail('arithmetic on a struct or enum')
    if(is_store(a).or.is_store(b))call fail('arithmetic requires scalar or tensor operands')
    if(is_text(a).or.is_text(b))then
      k=text_operator(op,a,b);return
    end if
    if(v(a)%ty>0.or.v(b)%ty>0.or.op=='//'.or.op=='%')then
      k=int_operation(op,a,b);return
    end if
    call broadcast_pair(a,b,lhs,rhs,shape)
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
    k=add(node(op=op,a=lhs,b=rhs,d=shape,prec=p))
  end function
  integer function builtin(name,args,m)result(k)
    character(*),intent(in)::name
    integer,intent(in)::args(:),m
    integer::a,b,j,p,r,lhs,rhs
    integer,allocatable::d(:)
    a=args(1);b=args(2);d=v(a)%d;p=max(4,v(a)%prec)
    if(any(name==[character(16)::'strassen','winograd','scaled_strassen','scaled_winograd']))then
      if(m/=2.or.axes(a)/=2.or.axes(b)/=2)call fail('seven-product operation expects two matrices')
      if(v(a)%prec/=v(b)%prec)call fail('seven-product precision mismatch')
      k=mat_node(a,b)
      v(k)%op='seven';aux(k)=merge(1,2,index(name,'strassen')>0)
      if(index(name,'scaled_')==1)then
        aux(k)=aux(k)+2;use_balance(v(k)%prec)=.true.
      end if
      use_seven(v(k)%prec)=.true.
      return
    end if
    if(library.and.name=='xor_or_ordered64')then
      if(m/=2.or.axes(a)/=2.or.axes(b)/=2)call fail('xor_or_ordered64 expects two matrices')
      if(v(a)%prec/=8.or.v(b)%prec/=8.or.v(a)%ty/=0.or.v(b)%ty/=0)call fail('expected FP64 matrices')
      k=mat_node(a,b)
      v(k)%op='xor_guarded'
      use_dense_leaf(8)=.true.
      return
    end if
    if(library.and.(name=='walsh64'.or.name=='xor_matmul64'))then
      if(axes(a)<1.or.axes(a)>2.or.v(a)%prec/=8.or.v(a)%ty/=0)call fail('expected FP64 array')
      if(iand(v(a)%d(1),v(a)%d(1)-1)/=0)call fail('Walsh length must be a power of two')
      if(name=='walsh64')then
        if(m/=1)call fail('walsh64 expects one input')
        k=add(node(op='walsh_kernel',a=a,d=v(a)%d,prec=8))
      else
        if(m/=2.or.axes(a)/=1.or.axes(b)<1.or.axes(b)>2.or.v(b)%prec/=8.or.v(b)%ty/=0)call fail('expected FP64 generator and array')
        if(v(a)%d(1)/=v(b)%d(1))call fail('XOR product inner dimensions differ')
        k=add(node(op='xor_kernel',a=a,b=b,d=v(b)%d,prec=8))
      end if
      return
    end if
    if(name=='unsafe_bytes')then
      if(deny_unsafe)call fail("unsafe operation blocked by --deny-unsafe",1404)
      if(m/=2.or.v(a)%ty/=ptr_kind)call fail('unsafe_bytes needs a pointer and length')
      call require_index(b)
      k=add(node(op='native_bytes',a=a,b=b,ty=bytes_kind,prec=8))
      return
    end if
    if(name=='null_ptr'.or.name=='is_null')then
      if(session.or.library)call fail('pointers require compiled program mode')
      uses_ffi=.true.
      if(name=='null_ptr')then
        if(m/=0)call fail('null_ptr expects no arguments')
        k=add(node(op='null_ptr',ty=ptr_kind,prec=8))
      else
        if(m/=1.or.v(a)%ty/=ptr_kind)call fail('is_null expects a pointer')
        k=add(node(op='is_null',a=a,prec=8))
      end if
      return
    end if
    if(v(a)%ty==ptr_kind.or.v(b)%ty==ptr_kind)call fail('unsupported pointer operation')
    if(name=='monotime')then
      if(m/=0.or.library)call fail('monotime() requires program mode and no arguments')
      k=add(node(op='monotime',prec=8))
      return
    end if
    k=runtime_builtin(name,args,m)
    if(k/=0)return
    if(is_record(a).or.is_record(b))call fail('select a struct member before calling '//name)
    k=store_builtin(name,args,m)
    if(k/=0)return
    if(is_store(b))call fail('invalid collection argument')
    k=text_builtin(name,args,m)
    if(k/=0)return
    k=int_builtin(name,args,m)
    if(k/=0)return
    select case(name)
    case('ones','zeros','arange','input','input64','reshape')
      r=merge(2,1,name=='reshape')
      if(m<r)call fail('expected at least one dimension')
      if(m-r+1>max_rank)call fail('rank exceeds FPP_MAX_RANK='//str(max_rank))
      deallocate(d);allocate(d(max(3,m-r+1)));d=0
      do j=r,m
        d(j-r+1)=whole(args(j),.false.)
      end do
      if(r==2)then
        k=add(node(op='reshape',a=a,d=d,prec=p,ty=v(a)%ty))
        if(v(k)%n/=v(a)%n)call fail('reshape changes element count')
      else if(name=='input'.or.name=='input64')then
        if(.not.library)call fail('input requires kernel or ir mode')
        if(nin>=size(inputs))call fail('too many inputs (FPP_MAX_PARAMS='//str(max_params)//')')
        k=add(node(op='input',d=d,prec=merge(8,4,name=='input64')))
        nin=nin+1;inputs(nin)=k
      else
        k=add(node(op=name,d=d))
      end if
    case('sum','mean','dot')
      if(m/=merge(2,1,name=='dot').or.d(1)==0)call fail('expected array arguments')
      if(m==2.and..not.same_shape(d,v(b)%d))call fail('dot shapes differ')
      k=add(node(op=name,a=a,b=b,prec=max(p,v(b)%prec)))
    case('matmul')
      if(m/=2)call fail('matmul requires two operands')
      k=mat_node(a,b)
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
        k=add(node(op='reshape',a=a,d=[v(a)%n,0,0],prec=p,ty=v(a)%ty))
      else
        k=add(node(op=name,a=a,d=d,prec=p,ty=v(a)%ty))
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
        call broadcast_pair(a,b,lhs,rhs,d)
        k=add(node(op=name,a=lhs,b=rhs,d=d,prec=max(p,v(b)%prec)))
      end if
    case('sin','cos','tan','asin','acos','atan','sinh','cosh','log','log10','erf','sigmoid', &
         'isfinite','isnan','isinf','signbit','trunc','round','floor','ceil')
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
      call fail('unknown function '//name,1102)
    end select
  end function
end module
