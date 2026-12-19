  subroutine emit_ieee(id)
    integer,intent(in) :: id
    integer a,p,j
    character(:),allocatable :: x,z,args,width,signbit
    a=v(id)%a;z=name(id)
    select case(v(id)%op)
    case('fp_bits')
      p=v(a)%prec
      call put(z//'=ibits(int(transfer('//ref(a)//',0_'//str(p)//'),16),0,'//str(p*8)//')')
    case('fp_from_bits')
      p=v(id)%prec;width=str(p);signbit=str(8*p-1);x=ref(a)
      ! Convert unsigned bits to an in-range signed word before TRANSFER.
      args='ibits('//x//',0,'//signbit//')-ibits('//x//','//signbit//',1)*shiftl(1_16,'//signbit//')'
      call put(z//'=transfer(int('//args//','//width//'),0.0_'//width//')')
    case('fp_probe','fma')
      args=''
      do j=5,1,-1
        args=ref(v(a)%b)//','//args
        a=v(a)%a
      end do
      if(v(id)%op=='fma')then
        call put('block')
        call put('integer(4) :: fpp_unused_flags')
        call put('call fpp_observe'//kindstr(id)//'('//args//z//',fpp_unused_flags,'//location(id)//')')
        call put('end block')
      else
        args=args//z//'%field1,'//z//'%field2,'//location(id)
        call put('call fpp_observe'//kindstr(id)//'('//args//')')
      end if
    end select
  end subroutine
