! FIPS 180-4 SHA-256 over package bytes. All arithmetic that might otherwise
! overflow a signed 32-bit integer is done in 64 bits and explicitly masked.
module fpp_digest
  use iso_fortran_env,only:int64
  implicit none
  private
  public :: sha256
  integer,parameter :: w=int64
  integer(w),parameter :: mask=int(z'ffffffff',w)
  integer(w),parameter :: round_key(64)=[ &
    int(z'428a2f98',w),int(z'71374491',w),int(z'b5c0fbcf',w),int(z'e9b5dba5',w), &
    int(z'3956c25b',w),int(z'59f111f1',w),int(z'923f82a4',w),int(z'ab1c5ed5',w), &
    int(z'd807aa98',w),int(z'12835b01',w),int(z'243185be',w),int(z'550c7dc3',w), &
    int(z'72be5d74',w),int(z'80deb1fe',w),int(z'9bdc06a7',w),int(z'c19bf174',w), &
    int(z'e49b69c1',w),int(z'efbe4786',w),int(z'0fc19dc6',w),int(z'240ca1cc',w), &
    int(z'2de92c6f',w),int(z'4a7484aa',w),int(z'5cb0a9dc',w),int(z'76f988da',w), &
    int(z'983e5152',w),int(z'a831c66d',w),int(z'b00327c8',w),int(z'bf597fc7',w), &
    int(z'c6e00bf3',w),int(z'd5a79147',w),int(z'06ca6351',w),int(z'14292967',w), &
    int(z'27b70a85',w),int(z'2e1b2138',w),int(z'4d2c6dfc',w),int(z'53380d13',w), &
    int(z'650a7354',w),int(z'766a0abb',w),int(z'81c2c92e',w),int(z'92722c85',w), &
    int(z'a2bfe8a1',w),int(z'a81a664b',w),int(z'c24b8b70',w),int(z'c76c51a3',w), &
    int(z'd192e819',w),int(z'd6990624',w),int(z'f40e3585',w),int(z'106aa070',w), &
    int(z'19a4c116',w),int(z'1e376c08',w),int(z'2748774c',w),int(z'34b0bcb5',w), &
    int(z'391c0cb3',w),int(z'4ed8aa4a',w),int(z'5b9cca4f',w),int(z'682e6ff3',w), &
    int(z'748f82ee',w),int(z'78a5636f',w),int(z'84c87814',w),int(z'8cc70208',w), &
    int(z'90befffa',w),int(z'a4506ceb',w),int(z'bef9a3f7',w),int(z'c67178f2',w)]
contains
  pure integer(w) function rot(x,n)
    integer(w),intent(in)::x
    integer,intent(in)::n
    rot=ishftc(x,-n,32)
  end function
  pure subroutine compress(block,h)
    character(64),intent(in)::block
    integer(w),intent(inout)::h(8)
    integer(w) v(8),a(64),s,t,ch,maj
    integer i,j
    a(:16)=0
    do i=1,64
      j=(i+3)/4
      a(j)=a(j)*256+iachar(block(i:i))
    end do
    do i=17,64
      s=ieor(ieor(rot(a(i-15),7),rot(a(i-15),18)),shiftr(a(i-15),3))
      t=ieor(ieor(rot(a(i-2),17),rot(a(i-2),19)),shiftr(a(i-2),10))
      a(i)=iand(a(i-16)+a(i-7)+s+t,mask)
    end do
    v=h
    do i=1,64
      s=ieor(ieor(rot(v(1),2),rot(v(1),13)),rot(v(1),22))
      t=ieor(ieor(rot(v(5),6),rot(v(5),11)),rot(v(5),25))
      ch=ieor(iand(v(5),v(6)),iand(not(v(5)),v(7)))
      maj=ior(iand(v(1),v(2)),iand(v(3),ior(v(1),v(2))))
      t=t+v(8)+ch+round_key(i)+a(i)
      v(2:8)=v(1:7)
      v(1)=iand(t+s+maj,mask)
      v(5)=iand(v(5)+t,mask)
    end do
    h=iand(h+v,mask)
  end subroutine
  pure function sha256(data) result(digest)
    character(*),intent(in)::data
    character(64) digest
    character(128) tail
    integer(w) h(8),bits
    integer i,n,last
    h=[int(z'6a09e667',w),int(z'bb67ae85',w),int(z'3c6ef372',w),int(z'a54ff53a',w), &
       int(z'510e527f',w),int(z'9b05688c',w),int(z'1f83d9ab',w),int(z'5be0cd19',w)]
    do i=1,len(data)-63,64
      call compress(data(i:i+63),h)
    end do
    n=mod(len(data),64);bits=8_w*len(data,kind=w)
    tail=repeat(achar(0),len(tail))
    tail(:n)=data(len(data)-n+1:)
    tail(n+1:n+1)=char(128)
    last=merge(64,128,n<=55)
    do i=0,7
      tail(last-i:last-i)=achar(int(ibits(bits,i*8,8)))
    end do
    call compress(tail(1:64),h)
    if(last>64)call compress(tail(65:128),h)
    write(digest,'(8z8.8)')h
    do i=1,64
      if(digest(i:i)>='A'.and.digest(i:i)<='F')digest(i:i)=achar(iachar(digest(i:i))+32)
    end do
  end function
end module
