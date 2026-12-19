  ! Peak bin of one real channel from an interleaved table. This uses
  ! exactly the same complex transform and bin order as power2(), while
  ! keeping both components in the locked, reusable split workspace.
  integer(c_int64_t) function peak_bin(x,count,rows,column) bind(c,name="fpp_vdsp_peak64")result(bin)
    real(dp),intent(in)::x(0:*)
    integer(c_size_t),value::count
    integer(c_int64_t),value::rows,column
    integer m,l,rc,stride,start,last,j
    type(split_pair) workspace
    bin=-1
    if(rows<1.or.rows>2_c_int64_t**max_exp.or.count<1.or.count>huge(1))return
    m=int(rows)
    if(iand(m,m-1)/=0.or.mod(count,rows)/=0)return
    stride=int(count/rows)
    if(column<0.or.column>=stride)return
    start=int(column)
    if(m==1)then
      bin=0
      if(.not.ieee_is_finite(x(start)))bin=-2
      if(abs(x(start))>sqrt(huge(1.0_dp)))bin=-2
      return
    end if
    last=m/2
    call lock()
    call prepare(m,l,workspace,rc)
    bin=-3
    if(rc==0)then
      associate(z=>plans(l)%data)
        z(0:m-1)=x(start:int(count)-1:stride)
        z(m:2*m-1)=0.0_dp
        bin=-2
        if(all(ieee_is_finite(z(0:m-1))))then
          call fft(plans(l)%setup,workspace,1_c_intptr_t,int(l,c_size_t),1_c_int)
          do concurrent(j=0:last)
            z(j)=(z(j)*z(j)+z(j+m)*z(j+m))/real(m,dp)
          end do
          if(all(ieee_is_finite(z(0:last))))bin=maxloc(z(0:last),dim=1,kind=8)-1
        end if
      end associate
    end if
    call unlock()
  end function
