! Exhaustive interleaving oracle for two locations initially set to zero.
! Each row lists a single worker's program in order. 1,2 set x,y to one.
! -1,-2 read x,y and append the bit to that worker's observation.
program orders
  implicit none
  integer :: code(2,4),lengths(4),position(4),frequency(0:15),workers
  code=0
  workers=2
  code(:,1)=[1,-2];code(:,2)=[2,-1]
  call check('SB',6,14)
  code(:,1)=[1,2];code(:,2)=[-2,-1]
  call check('MP',6,11)
  workers=4
  code(:,1)=[1,0];code(:,2)=[2,0]
  code(:,3)=[-1,-2];code(:,4)=[-2,-1]
  call check('IRIW',180,65535-1024)
contains
  subroutine check(label,total,expected)
    character(*),intent(in) :: label
    integer,intent(in) :: total,expected
    integer :: j,mask
    lengths=count(code/=0,dim=1)
    frequency=0;position=0
    call visit([0,0],[0,0,0,0])
    mask=0
    do j=0,15
      if(frequency(j)>0)mask=ibset(mask,j)
    end do
    print '(a,18(1x,i0))',label,sum(frequency),mask,frequency
    if(mask/=expected.or.sum(frequency)/=total)error stop "unexpected SC outcome set"
  end subroutine
  recursive subroutine visit(memory,seen)
    integer,intent(in) :: memory(2),seen(4)
    integer :: t,step,action,new(2),record(4),outcome
    if(all(position==lengths))then
      outcome=0
      do t=1,workers
        outcome=shiftl(outcome,count(code(:,t)<0))+seen(t)
      end do
      frequency(outcome)=frequency(outcome)+1
      return
    end if
    do t=1,workers
      if(position(t)==lengths(t))cycle
      position(t)=position(t)+1
      step=position(t);action=code(step,t)
      new=memory;record=seen
      if(action>0)then
        new(action)=1
      else
        record(t)=2*seen(t)+memory(-action)
      end if
      call visit(new,record)
      position(t)=step-1
    end do
  end subroutine
end program
