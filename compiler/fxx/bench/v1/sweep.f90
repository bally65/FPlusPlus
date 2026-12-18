program sweep
 implicit none
 integer i,j,t,rows,cols,n,p,h
 character(16) v
 do p=4,8,4
 n=merge(128,96,p==4)
 do i=0,3
 rows=2**i
 do j=2,5
 cols=2**j
 if(rows*cols>128)cycle
 print '(a)', 'subroutine k'//s(p)//'_'//s(rows)//'_'//s(cols)//'(a,b,c) bind(c)'
 print '(a)','implicit none'
 print '(a)','integer,parameter::n='//s(n)//',width='//s(cols)//',height='//s(rows)
 print '(a)','real('//s(p)//'),intent(in)::a(n,n),b(n,n)'
 print '(a)','real('//s(p)//'),intent(out)::c(n,n)'
 print '(a)','real('//s(p)//')::acc(width,height),rhs(width)'
 print '(a)','integer r,j,k'
 print '(a)','do r=1,n,height','do j=1,n,width','acc=0','do k=1,n','rhs=b(j:j+width-1,k)'
 do h=1,rows
 print '(a)','acc(:,'//s(h)//')=acc(:,'//s(h)//')+a(k,r+'//s(h-1)//')*rhs'
 end do
 print '(a)','end do','c(j:j+width-1,r:r+height-1)=acc','end do','end do','end'
 end do
 end do
 end do
contains
 function s(ii)
 integer ii
 character(:),allocatable::s
 write(v,'(i0)')ii
 s=trim(v)
 end function
end program
