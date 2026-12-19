  subroutine apply_strip(n,band,uniform,x,y)
    integer,intent(in)::n
    logical,intent(in)::uniform
    real(8),intent(in)::band(*),x(n)
    real(8),intent(out)::y(n)
    real(8) left,diag,right
    integer j
    if(n==1)then
      y(1)=band(2)*x(1)
    else if(uniform)then
      left=band(1)
      diag=band(2)
      right=band(3)
      y(1)=diag*x(1)+right*x(2)
      if(left==-1.0_8.and.diag==2.0_8.and.right==-1.0_8)then
        do concurrent(j=2:n-1)
          y(j)=(2.0_8*x(j)-x(j-1))-x(j+1)
        end do
      else
        do concurrent(j=2:n-1)
          y(j)=(left*x(j-1)+diag*x(j))+right*x(j+1)
        end do
      end if
      y(n)=left*x(n-1)+diag*x(n)
    else
      y(1)=band(n+1)*x(1)+band(2*n+1)*x(2)
      do concurrent(j=2:n-1)
        y(j)=(band(j)*x(j-1)+band(n+j)*x(j))+band(2*n+j)*x(j+1)
      end do
      y(n)=band(n)*x(n-1)+band(2*n)*x(n)
    end if
  end subroutine
