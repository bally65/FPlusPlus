  subroutine seven_node(i,a,b)
    ! The external buffers are row-major. Multiply B^T by A^T using the
    ! column-major Fortran routine so no storage transposition is required.
    integer,intent(in)::i,a,b
    character(:),allocatable::x,y,z,p,m,k,n,mode,leaf
    p=kindstr(i);mode=str(1+mod(aux(i)-1,2))
    leaf=''
    if(sme_host)then
      leaf='fpp_leaf'//p//','
      if(sme_code(i)/=0)leaf='smeleaf'//str(sme_code(i))//','
    end if
    if(is_dynamic(i))then
      if(.not.is_dynamic(a).or..not.is_dynamic(b))call fail('internal mixed seven-product operands')
      x=buffer_name(a);y=buffer_name(b);z=buffer_name(i)
      m=name(a)//'%dims(1)';k=name(a)//'%dims(2)';n=name(b)//'%dims(2)'
      call put('if('//k//'/='//name(b)//'%dims(1))call fpp_error("matmul inner dimensions differ",'//location(i)//')')
      if(array_preview)call put('if(min('//m//','//n//','//k//')==0)'// &
          'call fpp_error("empty seven-product operand",'//location(i)//')')
      call put('call tensor_allocate('//name(i)//',int(['//m//','//n//'],8),'//p//','//location(i)//')')
    else
      x=name(a);y=name(b);z=name(i)
      m=str(v(a)%d(1));k=str(v(a)%d(2));n=str(v(b)%d(2))
    end if
    call put('block')
    call put('integer :: dm,dk,dn,rc')
    call put('real('//p//'),allocatable :: sx(:,:),sy(:,:),st(:,:)')
    if(aux(i)>2)then
      call put('real('//p//'),allocatable :: ascaled(:,:),bscaled(:,:)')
      call put('logical :: safe')
    end if
    call put('dm='//n//';dk='//k//';dn='//m)
    call put('allocate(sx(dm/2,dk/2),sy(dk/2,dn/2),st(dm/2,dn/2),stat=rc)')
    call put('if(rc/=0)error stop "seven-product temporary allocation"')
    if(aux(i)>2)then
      call put('allocate(ascaled(dm,dk),bscaled(dk,dn),stat=rc)')
      call put('if(rc/=0)error stop "scaling temporary allocation"')
      call put('call fpp_balance'//p//'(dm,dk,dn,'//y//','//x//',ascaled,bscaled,safe)')
      call put('if(safe)then')
      call put('call fpp_seven'//p//'(dm,dk,dn,ascaled,bscaled,'//z//','//mode//','//leaf//'sx,sy,st)')
      call put('else')
      call put('call fpp_leaf'//p//'(dm,dk,dn,'//y//',dm,'//x//',dk,'//z//',dm,.false.)')
      call put('end if')
    else
      call put('call fpp_seven'//p//'(dm,dk,dn,'//y//','//x//','//z//','//mode//','//leaf//'sx,sy,st)')
    end if
    call put('end block')
  end subroutine
  subroutine seven_helpers()
    integer j
    character(:),allocatable::p
    if(sme_host)then
      do j=1,nn
        if(sme_code(j)/=j.or.v(j)%op/='seven')cycle
        call put('subroutine smeleaf'//str(j)//'(m,k,n,a,lda,b,ldb,c,ldc,accumulate)')
        call put('integer,intent(in)::m,k,n,lda,ldb,ldc')
        call put('real(4),intent(in)::a(lda,*),b(ldb,*)')
        call put('real(4),intent(inout)::c(ldc,*)')
        call put('logical,intent(in)::accumulate')
        call put('if(fppsme'//str(j)//'(b,a,c,ldb,lda,ldc,merge(1,0,accumulate))/=0) error stop "invalid SME strides"')
        call put('end subroutine')
      end do
    end if
    do j=4,8,4
      if(.not.use_seven(j).and..not.use_dense_leaf(j))cycle
      p=str(j)
      if(use_balance(j))then
        call put('subroutine fpp_balance'//p//'(m,k,n,a,b,x,y,safe)')
        call put('integer,parameter :: wp='//p)
        call runtime_part('balance.inc')
        call put('end subroutine')
      end if
      if(use_seven(j))then
        if(sme_host)then
          call put('subroutine fpp_seven'//p//'(m,k,n,a,b,c,variant,leaf,x,y,p)')
          call put('integer,parameter :: wp='//p)
          call runtime_part('seven.inc')
        else
          call put('subroutine fpp_seven'//p//'(m,k,n,a,b,c,variant,x,y,p)')
          call put('integer,parameter :: wp='//p)
          call runtime_part('seven.inc','fpp_leaf'//p)
        end if
        call put('end subroutine')
      end if
      call put('subroutine fpp_leaf'//p//'(m,k,n,a,lda,b,ldb,c,ldc,accumulate)')
      call put('integer,parameter :: wp='//p)
      call runtime_part('seven_leaf.inc')
      call put('end subroutine')
    end do
  end subroutine
