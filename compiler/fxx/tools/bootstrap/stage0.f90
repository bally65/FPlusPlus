program stage
use seed_runtime
implicit none
logical :: b_test
character(:),allocatable :: x_seed_input
character(:),allocatable :: x_seed_result
x_seed_input=fx_read(fx_arg(1_8))
x_seed_result=g_compile_program(x_seed_input,fx_arg(1_8))
call fx_write(fx_arg(2_8),x_seed_result)
contains
recursive function g_strip(x_text) result(r_out)
implicit none
character(*),intent(in) :: x_text
character(:),allocatable :: r_out
logical :: b_test
integer(8) :: x_a
integer(8) :: x_b
x_a=(0_8)
x_b=fx_len(x_text)
do
b_test=(merge(1_8,0_8,x_a<x_b)/=0_8)
if (.not.b_test) exit
b_test=(merge(1_8,0_8,fx_ord(fx_at(x_text,x_a))>32_8)/=0_8)
if (b_test) then
exit
end if
x_a=fx_math(1,x_a,1_8)
end do
do
b_test=(merge(1_8,0_8,x_b>x_a)/=0_8)
if (.not.b_test) exit
b_test=(merge(1_8,0_8,fx_ord(fx_at(x_text,fx_math(2,x_b,1_8)))>32_8)/=0_8)
if (b_test) then
exit
end if
x_b=fx_math(2,x_b,1_8)
end do
r_out=fx_piece(x_text,x_a,x_b)
return
error stop 'function ended without return'
end function
recursive function g_prefix(x_s,x_token) result(r_out)
implicit none
character(*),intent(in) :: x_s
character(*),intent(in) :: x_token
integer(8) :: r_out
logical :: b_test
b_test=(merge(1_8,0_8,fx_len(x_s)<fx_len(x_token))/=0_8)
if (b_test) then
r_out=0_8
return
end if
b_test=(merge(1_8,0_8,fx_equal(fx_piece(x_s,0_8,fx_len(x_token)),x_token))/=0_8)
if (b_test) then
r_out=1_8
return
end if
r_out=0_8
return
error stop 'function ended without return'
end function
recursive function g_letter(x_c) result(r_out)
implicit none
character(*),intent(in) :: x_c
integer(8) :: r_out
logical :: b_test
integer(8) :: x_n
x_n=fx_ord(x_c)
b_test=(merge(1_8,0_8,x_n>=97_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,x_n<=122_8)/=0_8)
end if
if (b_test) then
r_out=1_8
return
end if
b_test=(merge(1_8,0_8,x_n==95_8)/=0_8)
if (b_test) then
r_out=1_8
return
end if
r_out=0_8
return
error stop 'function ended without return'
end function
recursive function g_digit(x_c) result(r_out)
implicit none
character(*),intent(in) :: x_c
integer(8) :: r_out
logical :: b_test
integer(8) :: x_n
x_n=fx_ord(x_c)
b_test=(merge(1_8,0_8,x_n>=48_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,x_n<=57_8)/=0_8)
end if
if (b_test) then
r_out=1_8
return
end if
r_out=0_8
return
error stop 'function ended without return'
end function
recursive function g_valid(x_id) result(r_out)
implicit none
character(*),intent(in) :: x_id
integer(8) :: r_out
logical :: b_test
integer(8) :: x_i
type(fx_iterator) :: iter_41
b_test=(merge(1_8,0_8,fx_len(x_id)==0_8)/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_len(x_id)>52_8)/=0_8)
end if
if (b_test) then
r_out=0_8
return
end if
b_test=(merge(1_8,0_8,g_letter(fx_at(x_id,0_8))==0_8)/=0_8)
if (b_test) then
r_out=0_8
return
end if
iter_41=fx_range(1_8,fx_len(x_id),1_8)
do
if (.not.fx_active(iter_41)) exit
x_i=fx_take(iter_41)
b_test=(merge(1_8,0_8,g_letter(fx_at(x_id,x_i))==0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,g_digit(fx_at(x_id,x_i))==0_8)/=0_8)
end if
if (b_test) then
r_out=0_8
return
end if
end do
r_out=1_8
return
error stop 'function ended without return'
end function
recursive function g_encoded(x_text) result(r_out)
implicit none
character(*),intent(in) :: x_text
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_quote
character(:),allocatable :: x_out
integer(8) :: x_i
character(:),allocatable :: x_c
x_quote=fx_chr(39_8)
x_out=x_quote
x_i=(0_8)
do
b_test=(merge(1_8,0_8,x_i<fx_len(x_text))/=0_8)
if (.not.b_test) exit
x_c=fx_at(x_text,x_i)
b_test=(merge(1_8,0_8,fx_ord(x_c)>=32_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 52'
b_test=(merge(1_8,0_8,fx_ord(x_c)>=127_8)/=0_8)
if (b_test) then
x_out=fx_join(fx_join(fx_join(fx_join(fx_join(x_out,x_quote),'//fx_chr('),fx_integer(fx_ord(x_c))),'_8)//'),x_quote)
else
b_test=(merge(1_8,0_8,fx_equal(x_c,x_quote))/=0_8)
if (b_test) then
x_out=fx_join(x_out,x_quote)
end if
x_out=fx_join(x_out,x_c)
end if
x_i=fx_math(1,x_i,1_8)
end do
r_out=fx_join(x_out,x_quote)
return
error stop 'function ended without return'
end function
recursive function g_note(x_text) result(r_out)
implicit none
character(*),intent(in) :: x_text
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_q
integer(8) :: x_i
character(:),allocatable :: x_c
x_q=''
x_i=(0_8)
do
b_test=(merge(1_8,0_8,x_i<fx_len(x_text))/=0_8)
if (.not.b_test) exit
x_c=fx_at(x_text,x_i)
b_test=(merge(1_8,0_8,fx_len(x_q)>0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_c,x_q))/=0_8)
if (b_test) then
x_q=''
end if
else
b_test=(merge(1_8,0_8,fx_equal(x_c,fx_chr(34_8)))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_c,fx_chr(39_8)))/=0_8)
end if
if (b_test) then
x_q=x_c
else
b_test=(merge(1_8,0_8,fx_equal(x_c,'#'))/=0_8)
if (b_test) then
r_out=fx_piece(x_text,0_8,x_i)
return
end if
end if
end if
x_i=fx_math(1,x_i,1_8)
end do
b_test=(merge(1_8,0_8,fx_equal(x_q,''))/=0_8)
if (.not.b_test) error stop 'assertion at line 75'
r_out=x_text
return
error stop 'function ended without return'
end function
recursive function g_top(x_text,x_token) result(r_out)
implicit none
character(*),intent(in) :: x_text
character(*),intent(in) :: x_token
integer(8) :: r_out
logical :: b_test
integer(8) :: x_level
character(:),allocatable :: x_q
integer(8) :: x_i
character(:),allocatable :: x_c
x_level=(0_8)
x_q=''
x_i=(0_8)
do
b_test=(merge(1_8,0_8,x_i<fx_len(x_text))/=0_8)
if (.not.b_test) exit
x_c=fx_at(x_text,x_i)
b_test=(merge(1_8,0_8,fx_len(x_q)>0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_c,x_q))/=0_8)
if (b_test) then
x_q=''
end if
else
b_test=(merge(1_8,0_8,fx_equal(x_c,fx_chr(34_8)))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_c,fx_chr(39_8)))/=0_8)
end if
if (b_test) then
x_q=x_c
else
b_test=(merge(1_8,0_8,x_level==0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_c,x_token))/=0_8)
end if
if (b_test) then
r_out=x_i
return
else
b_test=(merge(1_8,0_8,fx_equal(x_c,'('))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_c,'['))/=0_8)
end if
if (b_test) then
x_level=fx_math(1,x_level,1_8)
else
b_test=(merge(1_8,0_8,fx_equal(x_c,')'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_c,']'))/=0_8)
end if
if (b_test) then
x_level=fx_math(2,x_level,1_8)
b_test=(merge(1_8,0_8,x_level>=0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 95'
end if
end if
end if
end if
end if
x_i=fx_math(1,x_i,1_8)
end do
b_test=(merge(1_8,0_8,x_level==0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_q,''))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 97'
r_out=fx_math(2,0_8,1_8)
return
error stop 'function ended without return'
end function
recursive function g_value_type(x_name) result(r_out)
implicit none
character(*),intent(in) :: x_name
character(:),allocatable :: r_out
logical :: b_test
b_test=(merge(1_8,0_8,fx_equal(x_name,'i64'))/=0_8)
if (b_test) then
r_out='i'
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_name,'str'))/=0_8)
if (b_test) then
r_out='s'
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_name,'bytes'))/=0_8)
if (b_test) then
r_out='b'
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_name,'f64'))/=0_8)
if (b_test) then
r_out='r'
return
end if
b_test=(0_8/=0_8)
if (.not.b_test) error stop 'assertion at line 14'
r_out=''
return
error stop 'function ended without return'
end function
recursive function g_type_name(x_tag,x_parameter) result(r_out)
implicit none
character(*),intent(in) :: x_tag
integer(8),intent(in) :: x_parameter
character(:),allocatable :: r_out
logical :: b_test
b_test=(merge(1_8,0_8,fx_equal(x_tag,'s'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_tag,'b'))/=0_8)
end if
if (b_test) then
b_test=(merge(1_8,0_8,x_parameter==1_8)/=0_8)
if (b_test) then
r_out='character(*)'
return
end if
r_out='character(:),allocatable'
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_tag,'i'))/=0_8)
if (b_test) then
r_out='integer(8)'
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_tag,'r'))/=0_8)
if (.not.b_test) error stop 'assertion at line 24'
r_out='real(8)'
return
error stop 'function ended without return'
end function
recursive function g_lookup(x_env,x_id) result(r_out)
implicit none
character(*),intent(in) :: x_env
character(*),intent(in) :: x_id
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_pattern
integer(8) :: x_start
integer(8) :: x_mark
character(:),allocatable :: x_tail
integer(8) :: x_stop
x_pattern=fx_join(fx_join('|',x_id),'=')
x_start=fx_find(x_env,x_pattern)
b_test=(merge(1_8,0_8,x_start<0_8)/=0_8)
if (b_test) then
r_out=''
return
end if
x_mark=fx_math(1,x_start,fx_len(x_pattern))
x_tail=fx_piece(x_env,x_mark,fx_len(x_env))
x_stop=fx_find(x_tail,'|')
b_test=(merge(1_8,0_8,x_stop>=0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 35'
r_out=fx_piece(x_tail,0_8,x_stop)
return
error stop 'function ended without return'
end function
recursive function g_register(x_env,x_id,x_tp) result(r_out)
implicit none
character(*),intent(in) :: x_env
character(*),intent(in) :: x_id
character(*),intent(in) :: x_tp
character(:),allocatable :: r_out
logical :: b_test
b_test=(merge(1_8,0_8,g_valid(x_id)==1_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 39'
b_test=(merge(1_8,0_8,fx_equal(g_lookup(x_env,x_id),''))/=0_8)
if (.not.b_test) error stop 'assertion at line 40'
r_out=fx_join(fx_join(fx_join(fx_join(x_env,x_id),'='),x_tp),'|')
return
error stop 'function ended without return'
end function
recursive function g_precedence(x_op) result(r_out)
implicit none
character(*),intent(in) :: x_op
integer(8) :: r_out
logical :: b_test
b_test=(merge(1_8,0_8,fx_equal(x_op,' or '))/=0_8)
if (b_test) then
r_out=1_8
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_op,' and '))/=0_8)
if (b_test) then
r_out=2_8
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_op,'=='))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'!='))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'<'))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'>'))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'<='))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'>='))/=0_8)
end if
if (b_test) then
r_out=3_8
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_op,'+'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'-'))/=0_8)
end if
if (b_test) then
r_out=4_8
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_op,'*'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'/'))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'//'))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'%'))/=0_8)
end if
if (b_test) then
r_out=5_8
return
end if
r_out=99_8
return
error stop 'function ended without return'
end function
recursive function g_operation(x_s,x_i) result(r_out)
implicit none
character(*),intent(in) :: x_s
integer(8),intent(in) :: x_i
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_pair
b_test=(merge(1_8,0_8,fx_equal(fx_piece(x_s,x_i,fx_math(1,x_i,5_8)),' and '))/=0_8)
if (b_test) then
r_out=' and '
return
end if
b_test=(merge(1_8,0_8,fx_equal(fx_piece(x_s,x_i,fx_math(1,x_i,4_8)),' or '))/=0_8)
if (b_test) then
r_out=' or '
return
end if
x_pair=fx_piece(x_s,x_i,fx_math(1,x_i,2_8))
b_test=(merge(1_8,0_8,fx_equal(x_pair,'=='))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_pair,'!='))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_pair,'<='))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_pair,'>='))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_pair,'//'))/=0_8)
end if
if (b_test) then
r_out=x_pair
return
end if
r_out=fx_at(x_s,x_i)
return
error stop 'function ended without return'
end function
recursive function g_exponent_sign(x_text,x_pos) result(r_out)
implicit none
character(*),intent(in) :: x_text
integer(8),intent(in) :: x_pos
integer(8) :: r_out
logical :: b_test
integer(8) :: x_k
integer(8) :: x_seen
character(:),allocatable :: x_c
b_test=(merge(1_8,0_8,x_pos<2_8)/=0_8)
if (b_test) then
r_out=0_8
return
end if
b_test=(merge(1_8,0_8,.not.fx_equal(fx_at(x_text,fx_math(2,x_pos,1_8)),'e'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,.not.fx_equal(fx_at(x_text,fx_math(2,x_pos,1_8)),'E'))/=0_8)
end if
if (b_test) then
r_out=0_8
return
end if
x_k=fx_math(2,x_pos,2_8)
x_seen=(0_8)
do
b_test=(merge(1_8,0_8,x_k>=0_8)/=0_8)
if (.not.b_test) exit
x_c=fx_at(x_text,x_k)
b_test=(g_digit(x_c)/=0_8)
if (b_test) then
x_seen=(1_8)
else
b_test=(merge(1_8,0_8,.not.fx_equal(x_c,'.'))/=0_8)
if (b_test) then
b_test=(g_letter(x_c)/=0_8)
if (b_test) then
r_out=0_8
return
end if
exit
end if
end if
x_k=fx_math(2,x_k,1_8)
end do
r_out=x_seen
return
error stop 'function ended without return'
end function
recursive function g_split_op(x_s) result(r_out)
implicit none
character(*),intent(in) :: x_s
integer(8) :: r_out
logical :: b_test
integer(8) :: x_i
integer(8) :: x_pos
integer(8) :: x_level
integer(8) :: x_best
character(:),allocatable :: x_q
character(:),allocatable :: x_last
character(:),allocatable :: x_c
character(:),allocatable :: x_op
integer(8) :: x_rank
x_i=(0_8)
x_pos=(fx_math(2,0_8,1_8))
x_level=(0_8)
x_best=(90_8)
x_q=''
x_last='('
do
b_test=(merge(1_8,0_8,x_i<fx_len(x_s))/=0_8)
if (.not.b_test) exit
x_c=fx_at(x_s,x_i)
b_test=(merge(1_8,0_8,fx_len(x_q)>0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_c,x_q))/=0_8)
if (b_test) then
x_q=''
x_last='q'
end if
else
b_test=(merge(1_8,0_8,fx_equal(x_c,fx_chr(34_8)))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_c,fx_chr(39_8)))/=0_8)
end if
if (b_test) then
x_q=x_c
else
b_test=(merge(1_8,0_8,fx_equal(x_c,'('))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_c,'['))/=0_8)
end if
if (b_test) then
x_level=fx_math(1,x_level,1_8)
else
b_test=(merge(1_8,0_8,fx_equal(x_c,')'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_c,']'))/=0_8)
end if
if (b_test) then
x_level=fx_math(2,x_level,1_8)
b_test=(merge(1_8,0_8,x_level>=0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 103'
x_last=')'
else
b_test=(merge(1_8,0_8,x_level==0_8)/=0_8)
if (b_test) then
x_op=g_operation(x_s,x_i)
x_rank=g_precedence(x_op)
b_test=(merge(1_8,0_8,fx_equal(x_op,'-'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'+'))/=0_8)
end if
if (b_test) then
b_test=(merge(1_8,0_8,fx_find('(=<>!-+*/%,',x_last)>=0_8)/=0_8)
if (.not.b_test) then
b_test=(g_exponent_sign(x_s,x_i)/=0_8)
end if
if (b_test) then
x_rank=(99_8)
end if
end if
b_test=(merge(1_8,0_8,x_rank<=x_best)/=0_8)
if (b_test) then
x_pos=x_i
x_best=x_rank
end if
b_test=(merge(1_8,0_8,.not.fx_equal(x_c,' '))/=0_8)
if (b_test) then
x_last=x_c
end if
b_test=(merge(1_8,0_8,fx_len(x_op)>1_8)/=0_8)
if (b_test) then
x_i=fx_math(2,fx_math(1,x_i,fx_len(x_op)),1_8)
x_last='='
end if
end if
end if
end if
end if
end if
x_i=fx_math(1,x_i,1_8)
end do
b_test=(merge(1_8,0_8,x_level==0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_len(x_q)==0_8)/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 120'
r_out=x_pos
return
error stop 'function ended without return'
end function
recursive function g_binary(x_op,x_left,x_right) result(r_out)
implicit none
character(*),intent(in) :: x_op
character(*),intent(in) :: x_left
character(*),intent(in) :: x_right
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_a
character(:),allocatable :: x_b
character(:),allocatable :: x_ty
character(:),allocatable :: x_comparison
character(:),allocatable :: x_cmp
x_a=fx_piece(x_left,1_8,fx_len(x_left))
x_b=fx_piece(x_right,1_8,fx_len(x_right))
x_ty=fx_at(x_left,0_8)
b_test=(merge(1_8,0_8,fx_equal(x_ty,fx_at(x_right,0_8)))/=0_8)
if (.not.b_test) error stop 'assertion at line 127'
b_test=(merge(1_8,0_8,fx_equal(x_op,'+'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_ty,'s'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_ty,'b'))/=0_8)
end if
end if
if (b_test) then
r_out=fx_join(fx_join(fx_join(fx_join(fx_join(x_ty,'fx_join('),x_a),','),x_b),')')
return
end if
b_test=(merge(1_8,0_8,g_precedence(x_op)>=3_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 131'
b_test=(merge(1_8,0_8,g_precedence(x_op)==3_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_ty,'s'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_ty,'b'))/=0_8)
end if
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'=='))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'!='))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 134'
x_comparison=fx_join(fx_join(fx_join(fx_join('fx_equal(',x_a),','),x_b),')')
b_test=(merge(1_8,0_8,fx_equal(x_op,'!='))/=0_8)
if (b_test) then
x_comparison=fx_join('.not.',x_comparison)
end if
r_out=fx_join(fx_join('imerge(1_8,0_8,',x_comparison),')')
return
end if
x_cmp=x_op
b_test=(merge(1_8,0_8,fx_equal(x_op,'!='))/=0_8)
if (b_test) then
x_cmp='/='
end if
r_out=fx_join(fx_join(fx_join(fx_join('imerge(1_8,0_8,',x_a),x_cmp),x_b),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_ty,'i'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_ty,'r'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 143'
b_test=(merge(1_8,0_8,fx_equal(x_ty,'i'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,'+'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join(fx_join(fx_join('ifx_math(1,',x_a),','),x_b),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_op,'-'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join(fx_join(fx_join('ifx_math(2,',x_a),','),x_b),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_op,'*'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join(fx_join(fx_join('ifx_math(3,',x_a),','),x_b),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_op,'//'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join(fx_join(fx_join('ifx_math(4,',x_a),','),x_b),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_op,'/'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join(fx_join(fx_join('r(real(',x_a),',8)/real('),x_b),',8))')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_op,'%'))/=0_8)
if (.not.b_test) error stop 'assertion at line 155'
r_out=fx_join(fx_join(fx_join(fx_join('ifx_math(5,',x_a),','),x_b),')')
return
end if
b_test=(merge(1_8,0_8,.not.fx_equal(x_op,'//'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,.not.fx_equal(x_op,'%'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 157'
r_out=fx_join(fx_join(fx_join(fx_join(fx_join(x_ty,'('),x_a),x_op),x_b),')')
return
error stop 'function ended without return'
end function
recursive function g_builtin(x_id,x_args,x_types,x_signatures) result(r_out)
implicit none
character(*),intent(in) :: x_id
character(*),intent(in) :: x_args
character(*),intent(in) :: x_types
character(*),intent(in) :: x_signatures
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_sig
b_test=(merge(1_8,0_8,fx_equal(x_id,'bytes'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'s'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'b'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 162'
r_out=fx_join(fx_join('b(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'byte_chr'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'i'))/=0_8)
if (.not.b_test) error stop 'assertion at line 165'
r_out=fx_join(fx_join('bfx_byte(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'read_bytes'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'s'))/=0_8)
if (.not.b_test) error stop 'assertion at line 168'
r_out=fx_join(fx_join('bfx_load(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'write_bytes'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'sb'))/=0_8)
if (.not.b_test) error stop 'assertion at line 171'
r_out=fx_join(fx_join('vcall fx_write(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'base64_encode'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'b'))/=0_8)
if (.not.b_test) error stop 'assertion at line 174'
r_out=fx_join(fx_join('sfx_base64(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'len'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'b'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join('ilen(',x_args),',kind=8)')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_types,'s'))/=0_8)
if (.not.b_test) error stop 'assertion at line 179'
r_out=fx_join(fx_join('ifx_len(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'ord'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'s'))/=0_8)
if (.not.b_test) error stop 'assertion at line 182'
r_out=fx_join(fx_join('ifx_ord(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'chr'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'i'))/=0_8)
if (.not.b_test) error stop 'assertion at line 185'
r_out=fx_join(fx_join('sfx_chr(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'str'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'b'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join('sfx_decode(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_types,'i'))/=0_8)
if (.not.b_test) error stop 'assertion at line 190'
r_out=fx_join(fx_join('sfx_integer(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'read_text'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'s'))/=0_8)
if (.not.b_test) error stop 'assertion at line 193'
r_out=fx_join(fx_join('sfx_read(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'int_arg'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'i'))/=0_8)
if (.not.b_test) error stop 'assertion at line 196'
r_out=fx_join(fx_join('ifx_int(fx_arg(',x_args),'))')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'argc'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,''))/=0_8)
if (.not.b_test) error stop 'assertion at line 199'
r_out='iint(command_argument_count(),8)'
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'byte_len'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'s'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'b'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 202'
r_out=fx_join(fx_join('ilen(',x_args),',kind=8)')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'text_arg'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'i'))/=0_8)
if (.not.b_test) error stop 'assertion at line 205'
r_out=fx_join(fx_join('sfx_arg(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'find'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'bb'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join('i(index(',x_args),',kind=8)-1_8)')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_types,'ss'))/=0_8)
if (.not.b_test) error stop 'assertion at line 210'
r_out=fx_join(fx_join('ifx_find(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'i64'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'s'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join('ifx_int(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_types,'i'))/=0_8)
if (.not.b_test) error stop 'assertion at line 215'
r_out=fx_join(fx_join('i(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'f64'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'i'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'r'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 218'
r_out=fx_join(fx_join('rreal(',x_args),',8)')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'sqrt'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_id,'exp'))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_id,'log'))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_id,'sin'))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_id,'cos'))/=0_8)
end if
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_id,'tanh'))/=0_8)
end if
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'r'))/=0_8)
if (.not.b_test) error stop 'assertion at line 221'
r_out=fx_join(fx_join(fx_join(fx_join('r',x_id),'('),x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'abs'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'i'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'r'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 224'
b_test=(merge(1_8,0_8,fx_equal(x_types,'i'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join('ifx_abs(',x_args),')')
return
end if
r_out=fx_join(fx_join('rabs(',x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'min'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_id,'max'))/=0_8)
end if
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'ii'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'rr'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 229'
r_out=fx_join(fx_join(fx_join(fx_join(fx_at(x_types,0_8),x_id),'('),x_args),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_id,'write_text'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_types,'ss'))/=0_8)
if (.not.b_test) error stop 'assertion at line 232'
r_out=fx_join(fx_join('vcall fx_write(',x_args),')')
return
end if
x_sig=g_lookup(x_signatures,x_id)
b_test=(merge(1_8,0_8,fx_len(x_sig)>0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 235'
b_test=(merge(1_8,0_8,fx_equal(fx_piece(x_sig,1_8,fx_len(x_sig)),x_types))/=0_8)
if (.not.b_test) error stop 'assertion at line 236'
r_out=fx_join(fx_join(fx_join(fx_join(fx_join(fx_at(x_sig,0_8),'g_'),x_id),'('),x_args),')')
return
error stop 'function ended without return'
end function
recursive function g_numeric(x_s) result(r_out)
implicit none
character(*),intent(in) :: x_s
character(:),allocatable :: r_out
logical :: b_test
integer(8) :: x_n
integer(8) :: x_k
integer(8) :: x_count
integer(8) :: x_decimal
integer(8) :: x_first
character(:),allocatable :: x_limit
character(:),allocatable :: x_text
integer(8) :: x_j
type(fx_iterator) :: iter_274
x_n=fx_len(x_s)
x_k=(0_8)
x_count=(0_8)
x_decimal=(0_8)
do
b_test=(merge(1_8,0_8,x_k<x_n)/=0_8)
if (b_test) then
b_test=(g_digit(fx_at(x_s,x_k))/=0_8)
end if
if (.not.b_test) exit
x_count=fx_math(1,x_count,1_8)
x_k=fx_math(1,x_k,1_8)
end do
b_test=(merge(1_8,0_8,x_k<x_n)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,x_k),'.'))/=0_8)
end if
if (b_test) then
x_k=fx_math(1,x_k,1_8)
x_decimal=(1_8)
do
b_test=(merge(1_8,0_8,x_k<x_n)/=0_8)
if (b_test) then
b_test=(g_digit(fx_at(x_s,x_k))/=0_8)
end if
if (.not.b_test) exit
x_count=fx_math(1,x_count,1_8)
x_k=fx_math(1,x_k,1_8)
end do
end if
b_test=(merge(1_8,0_8,x_count>0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 254'
b_test=(merge(1_8,0_8,x_k<x_n)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,x_k),'e'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,x_k),'E'))/=0_8)
end if
end if
if (b_test) then
x_decimal=(1_8)
x_k=fx_math(1,x_k,1_8)
b_test=(merge(1_8,0_8,x_k<x_n)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,x_k),'+'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,x_k),'-'))/=0_8)
end if
end if
if (b_test) then
x_k=fx_math(1,x_k,1_8)
end if
x_first=x_k
do
b_test=(merge(1_8,0_8,x_k<x_n)/=0_8)
if (b_test) then
b_test=(g_digit(fx_at(x_s,x_k))/=0_8)
end if
if (.not.b_test) exit
x_k=fx_math(1,x_k,1_8)
end do
b_test=(merge(1_8,0_8,x_k>x_first)/=0_8)
if (.not.b_test) error stop 'assertion at line 263'
end if
b_test=(merge(1_8,0_8,x_k==x_n)/=0_8)
if (.not.b_test) error stop 'assertion at line 264'
b_test=(x_decimal/=0_8)
if (b_test) then
r_out=fx_join(fx_join('r',x_s),'_8')
return
end if
x_limit='9223372036854775807'
x_k=(0_8)
do
b_test=(merge(1_8,0_8,fx_math(1,x_k,1_8)<x_n)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,x_k),'0'))/=0_8)
end if
if (.not.b_test) exit
x_k=fx_math(1,x_k,1_8)
end do
x_text=fx_piece(x_s,x_k,fx_len(x_s))
b_test=(merge(1_8,0_8,fx_len(x_text)<=fx_len(x_limit))/=0_8)
if (.not.b_test) error stop 'assertion at line 272'
b_test=(merge(1_8,0_8,fx_len(x_text)==fx_len(x_limit))/=0_8)
if (b_test) then
iter_274=fx_range(0_8,fx_len(x_limit),1_8)
do
if (.not.fx_active(iter_274)) exit
x_j=fx_take(iter_274)
b_test=(merge(1_8,0_8,fx_ord(fx_at(x_text,x_j))<fx_ord(fx_at(x_limit,x_j)))/=0_8)
if (b_test) then
exit
end if
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_text,x_j),fx_at(x_limit,x_j)))/=0_8)
if (.not.b_test) error stop 'assertion at line 277'
end do
end if
r_out=fx_join(fx_join('i',x_text),'_8')
return
error stop 'function ended without return'
end function
recursive function g_expression(x_raw,x_env,x_sigs) result(r_out)
implicit none
character(*),intent(in) :: x_raw
character(*),intent(in) :: x_env
character(*),intent(in) :: x_sigs
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_s
integer(8) :: x_n
integer(8) :: x_p
character(:),allocatable :: x_op
character(:),allocatable :: x_left
character(:),allocatable :: x_right
character(:),allocatable :: x_term
character(:),allocatable :: x_literal
integer(8) :: x_i
integer(8) :: x_start
character(:),allocatable :: x_fn
character(:),allocatable :: x_tail
character(:),allocatable :: x_values
character(:),allocatable :: x_types
integer(8) :: x_comma
character(:),allocatable :: x_arg
integer(8) :: x_pos
character(:),allocatable :: x_label
character(:),allocatable :: x_tp
character(:),allocatable :: x_name
character(:),allocatable :: x_index_text
integer(8) :: x_cut
character(:),allocatable :: x_location
character(:),allocatable :: x_lo
character(:),allocatable :: x_hi
character(:),allocatable :: x_ty
x_s=g_strip(x_raw)
x_n=fx_len(x_s)
b_test=(merge(1_8,0_8,x_n>0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 283'
x_p=g_split_op(x_s)
b_test=(merge(1_8,0_8,x_p>=0_8)/=0_8)
if (b_test) then
x_op=g_operation(x_s,x_p)
x_left=g_expression(fx_piece(x_s,0_8,x_p),x_env,x_sigs)
x_right=g_expression(fx_piece(x_s,fx_math(1,x_p,fx_len(x_op)),fx_len(x_s)),x_env,x_sigs)
r_out=g_binary(x_op,x_left,x_right)
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_s,'-9223372036854775808'))/=0_8)
if (b_test) then
r_out='i(-9223372036854775807_8-1_8)'
return
end if
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,0_8),'-'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,0_8),'+'))/=0_8)
end if
if (b_test) then
x_term=g_expression(fx_piece(x_s,1_8,fx_len(x_s)),x_env,x_sigs)
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_term,0_8),'i'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_term,0_8),'r'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 294'
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,0_8),'+'))/=0_8)
if (b_test) then
r_out=x_term
return
end if
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_term,0_8),'i'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join('ifx_math(2,0_8,',fx_piece(x_term,1_8,fx_len(x_term))),')')
return
end if
r_out=fx_join(fx_join('r(-',fx_piece(x_term,1_8,fx_len(x_term))),')')
return
end if
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,0_8),'('))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,fx_math(2,x_n,1_8)),')'))/=0_8)
if (.not.b_test) error stop 'assertion at line 301'
r_out=g_expression(fx_piece(x_s,1_8,fx_math(2,x_n,1_8)),x_env,x_sigs)
return
end if
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,0_8),fx_chr(39_8)))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,0_8),fx_chr(34_8)))/=0_8)
end if
if (b_test) then
b_test=(merge(1_8,0_8,x_n>=2_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,fx_math(2,x_n,1_8)),fx_at(x_s,0_8)))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 304'
x_literal=''
x_i=(1_8)
do
b_test=(merge(1_8,0_8,x_i<fx_math(2,x_n,1_8))/=0_8)
if (.not.b_test) exit
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,x_i),fx_at(x_s,0_8)))/=0_8)
if (b_test) then
x_i=fx_math(1,x_i,1_8)
b_test=(merge(1_8,0_8,x_i<fx_math(2,x_n,1_8))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,x_i),fx_at(x_s,0_8)))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 310'
end if
x_literal=fx_join(x_literal,fx_at(x_s,x_i))
x_i=fx_math(1,x_i,1_8)
end do
r_out=fx_join('s',g_encoded(x_literal))
return
end if
b_test=(g_digit(fx_at(x_s,0_8))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,0_8),'.'))/=0_8)
end if
if (b_test) then
r_out=g_numeric(x_s)
return
end if
x_start=g_top(x_s,'(')
b_test=(merge(1_8,0_8,x_start>0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,fx_math(2,x_n,1_8)),')'))/=0_8)
if (.not.b_test) error stop 'assertion at line 318'
x_fn=g_strip(fx_piece(x_s,0_8,x_start))
b_test=(merge(1_8,0_8,g_valid(x_fn)==1_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 320'
x_tail=g_strip(fx_piece(x_s,fx_math(1,x_start,1_8),fx_math(2,x_n,1_8)))
x_values=''
x_types=''
do
b_test=(merge(1_8,0_8,fx_len(x_tail)>0_8)/=0_8)
if (.not.b_test) exit
x_comma=g_top(x_tail,',')
b_test=(merge(1_8,0_8,x_comma<0_8)/=0_8)
if (b_test) then
x_comma=fx_len(x_tail)
end if
x_arg=g_expression(fx_piece(x_tail,0_8,x_comma),x_env,x_sigs)
b_test=(merge(1_8,0_8,fx_len(x_values)>0_8)/=0_8)
if (b_test) then
x_values=fx_join(x_values,',')
end if
x_values=fx_join(x_values,fx_piece(x_arg,1_8,fx_len(x_arg)))
x_types=fx_join(x_types,fx_at(x_arg,0_8))
x_tail=g_strip(fx_piece(x_tail,fx_math(1,x_comma,1_8),fx_len(x_tail)))
end do
r_out=g_builtin(x_fn,x_values,x_types,x_sigs)
return
end if
x_pos=g_top(x_s,'[')
b_test=(merge(1_8,0_8,x_pos>0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,fx_math(2,x_n,1_8)),']'))/=0_8)
if (.not.b_test) error stop 'assertion at line 337'
x_label=g_strip(fx_piece(x_s,0_8,x_pos))
x_tp=g_lookup(x_env,x_label)
b_test=(merge(1_8,0_8,fx_equal(x_tp,'s'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_tp,'b'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 340'
x_name=fx_join('x_',x_label)
x_index_text=fx_piece(x_s,fx_math(1,x_pos,1_8),fx_math(2,x_n,1_8))
x_cut=g_top(x_index_text,':')
b_test=(merge(1_8,0_8,x_cut<0_8)/=0_8)
if (b_test) then
x_location=g_expression(x_index_text,x_env,x_sigs)
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_location,0_8),'i'))/=0_8)
if (.not.b_test) error stop 'assertion at line 346'
b_test=(merge(1_8,0_8,fx_equal(x_tp,'b'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join(fx_join(fx_join('ifx_byte_at(',x_name),','),fx_piece(x_location,1_8,fx_len(x_location))),')')
return
end if
r_out=fx_join(fx_join(fx_join(fx_join('sfx_at(',x_name),','),fx_piece(x_location,1_8,fx_len(x_location))),')')
return
end if
x_lo='i0_8'
x_hi=fx_join(fx_join('ifx_len(',x_name),')')
b_test=(merge(1_8,0_8,fx_equal(x_tp,'b'))/=0_8)
if (b_test) then
x_hi=fx_join(fx_join('ilen(',x_name),',kind=8)')
end if
b_test=(merge(1_8,0_8,x_cut>0_8)/=0_8)
if (b_test) then
x_lo=g_expression(fx_piece(x_index_text,0_8,x_cut),x_env,x_sigs)
end if
b_test=(merge(1_8,0_8,fx_math(1,x_cut,1_8)<fx_len(x_index_text))/=0_8)
if (b_test) then
x_hi=g_expression(fx_piece(x_index_text,fx_math(1,x_cut,1_8),fx_len(x_index_text)),x_env,x_sigs)
end if
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_lo,0_8),'i'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_hi,0_8),'i'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 358'
b_test=(merge(1_8,0_8,fx_equal(x_tp,'b'))/=0_8)
if (b_test) then
r_out=fx_join(fx_join(fx_join(fx_join(fx_join(fx_join('bfx_subbytes(',x_name),','),fx_piece(x_lo,1_8,fx_len(x_lo))),','),fx_piece(x_hi,1_8,fx_len(x_hi))),')')
return
end if
r_out=fx_join(fx_join(fx_join(fx_join(fx_join(fx_join('sfx_piece(',x_name),','),fx_piece(x_lo,1_8,fx_len(x_lo))),','),fx_piece(x_hi,1_8,fx_len(x_hi))),')')
return
end if
b_test=(merge(1_8,0_8,g_valid(x_s)==1_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 362'
x_ty=g_lookup(x_env,x_s)
b_test=(merge(1_8,0_8,fx_len(x_ty)==1_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 364'
r_out=fx_join(fx_join(x_ty,'x_'),x_s)
return
error stop 'function ended without return'
end function
recursive function g_parse_header(x_text,x_part) result(r_out)
implicit none
character(*),intent(in) :: x_text
integer(8),intent(in) :: x_part
character(:),allocatable :: r_out
logical :: b_test
integer(8) :: x_p
integer(8) :: x_q
character(:),allocatable :: x_name
character(:),allocatable :: x_mark
character(:),allocatable :: x_kind
character(:),allocatable :: x_signature
character(:),allocatable :: x_params
character(:),allocatable :: x_env
character(:),allocatable :: x_nl
character(:),allocatable :: x_decls
character(:),allocatable :: x_tail
integer(8) :: x_comma
character(:),allocatable :: x_item
integer(8) :: x_pos
character(:),allocatable :: x_label
character(:),allocatable :: x_tag
character(:),allocatable :: x_begin
b_test=(merge(1_8,0_8,g_prefix(x_text,'def ')==1_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 369'
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_text,fx_math(2,0_8,1_8)),':'))/=0_8)
if (.not.b_test) error stop 'assertion at line 370'
x_p=g_top(x_text,'(')
x_q=fx_find(x_text,')')
b_test=(merge(1_8,0_8,x_p>4_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,x_q>x_p)/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 373'
x_name=g_strip(fx_piece(x_text,4_8,x_p))
b_test=(merge(1_8,0_8,g_valid(x_name)==1_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 375'
x_mark=g_strip(fx_piece(x_text,fx_math(1,x_q,1_8),fx_math(2,fx_len(x_text),1_8)))
b_test=(merge(1_8,0_8,g_prefix(x_mark,'->')==1_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 377'
x_kind=g_value_type(g_strip(fx_piece(x_mark,2_8,fx_len(x_mark))))
x_signature=x_kind
x_params=''
x_env='|'
x_nl=fx_chr(10_8)
x_decls=''
x_tail=g_strip(fx_piece(x_text,fx_math(1,x_p,1_8),x_q))
do
b_test=(merge(1_8,0_8,fx_len(x_tail)>0_8)/=0_8)
if (.not.b_test) exit
x_comma=g_top(x_tail,',')
b_test=(merge(1_8,0_8,x_comma<0_8)/=0_8)
if (b_test) then
x_comma=fx_len(x_tail)
end if
x_item=g_strip(fx_piece(x_tail,0_8,x_comma))
x_pos=g_top(x_item,':')
b_test=(merge(1_8,0_8,x_pos>0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 391'
x_label=g_strip(fx_piece(x_item,0_8,x_pos))
x_tag=g_value_type(g_strip(fx_piece(x_item,fx_math(1,x_pos,1_8),fx_len(x_item))))
x_env=g_register(x_env,x_label,x_tag)
x_signature=fx_join(x_signature,x_tag)
b_test=(merge(1_8,0_8,fx_len(x_params)>0_8)/=0_8)
if (b_test) then
x_params=fx_join(x_params,',')
end if
x_params=fx_join(fx_join(x_params,'x_'),x_label)
x_decls=fx_join(fx_join(fx_join(fx_join(x_decls,g_type_name(x_tag,1_8)),',intent(in) :: x_'),x_label),x_nl)
x_tail=g_strip(fx_piece(x_tail,fx_math(1,x_comma,1_8),fx_len(x_tail)))
end do
b_test=(merge(1_8,0_8,x_part==1_8)/=0_8)
if (b_test) then
r_out=x_name
return
end if
b_test=(merge(1_8,0_8,x_part==2_8)/=0_8)
if (b_test) then
r_out=x_signature
return
end if
b_test=(merge(1_8,0_8,x_part==3_8)/=0_8)
if (b_test) then
x_begin=fx_join(fx_join(fx_join(fx_join(fx_join('recursive function g_',x_name),'('),x_params),') result(r_out)'),x_nl)
r_out=fx_join(fx_join(fx_join(fx_join(fx_join(fx_join(x_begin,'implicit none'),x_nl),x_decls),g_type_name(x_kind,0_8)),' :: r_out'),x_nl)
return
end if
b_test=(merge(1_8,0_8,x_part==4_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 408'
r_out=x_env
return
error stop 'function ended without return'
end function
recursive function g_margin(x_s) result(r_out)
implicit none
character(*),intent(in) :: x_s
integer(8) :: r_out
logical :: b_test
integer(8) :: x_i
x_i=(0_8)
do
b_test=(merge(1_8,0_8,x_i<fx_len(x_s))/=0_8)
if (.not.b_test) exit
b_test=(merge(1_8,0_8,.not.fx_equal(fx_at(x_s,x_i),' '))/=0_8)
if (b_test) then
exit
end if
x_i=fx_math(1,x_i,1_8)
end do
b_test=(merge(1_8,0_8,x_i<fx_len(x_s))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_ord(fx_at(x_s,x_i))>32_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 418'
end if
r_out=x_i
return
error stop 'function ended without return'
end function
recursive function g_signatures(x_source) result(r_out)
implicit none
character(*),intent(in) :: x_source
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_page
character(:),allocatable :: x_env
integer(8) :: x_begin
integer(8) :: x_end
type(fx_iterator) :: iter_427
character(:),allocatable :: x_raw
character(:),allocatable :: x_line
x_page=fx_join((x_source),(fx_chr(10_8)))
x_env='|'
x_begin=(0_8)
iter_427=fx_range(0_8,len(x_page,kind=8),1_8)
do
if (.not.fx_active(iter_427)) exit
x_end=fx_take(iter_427)
b_test=(merge(1_8,0_8,fx_byte_at(x_page,x_end)/=10_8)/=0_8)
if (b_test) then
cycle
end if
x_raw=g_note(fx_decode(fx_subbytes(x_page,x_begin,x_end)))
x_begin=fx_math(1,x_end,1_8)
x_line=g_strip(x_raw)
b_test=(merge(1_8,0_8,g_prefix(x_line,'def ')==1_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,g_margin(x_raw)==0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 434'
x_env=g_register(x_env,g_parse_header(x_line,1_8),g_parse_header(x_line,2_8))
end if
end do
r_out=x_env
return
error stop 'function ended without return'
end function
recursive function g_pop_frame(x_history) result(r_out)
implicit none
character(*),intent(in) :: x_history
character(:),allocatable :: r_out
logical :: b_test
integer(8) :: x_n
x_n=fx_len(x_history)
do
b_test=(merge(1_8,0_8,x_n>0_8)/=0_8)
if (.not.b_test) exit
x_n=fx_math(2,x_n,1_8)
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_history,x_n),'@'))/=0_8)
if (b_test) then
r_out=fx_piece(x_history,0_8,x_n)
return
end if
end do
b_test=(0_8/=0_8)
if (.not.b_test) error stop 'assertion at line 445'
r_out=''
return
error stop 'function ended without return'
end function
recursive function g_close_stack(x_code,x_levels) result(r_out)
implicit none
character(*),intent(in) :: x_code
character(*),intent(in) :: x_levels
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_out
integer(8) :: x_i
b_test=(merge(1_8,0_8,fx_equal(x_code,'w'))/=0_8)
if (b_test) then
r_out=fx_join('end do',fx_chr(10_8))
return
end if
b_test=(merge(1_8,0_8,fx_equal(x_code,'i'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_code,'e'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 451'
x_out=fx_join('end if',fx_chr(10_8))
x_i=fx_len(x_levels)
do
b_test=(merge(1_8,0_8,x_i>0_8)/=0_8)
if (.not.b_test) exit
x_i=fx_math(2,x_i,1_8)
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_levels,x_i),'@'))/=0_8)
if (b_test) then
exit
end if
x_out=fx_join(fx_join(x_out,'end if'),fx_chr(10_8))
end do
r_out=x_out
return
error stop 'function ended without return'
end function
recursive function g_predicate(x_raw,x_env,x_sigs) result(r_out)
implicit none
character(*),intent(in) :: x_raw
character(*),intent(in) :: x_env
character(*),intent(in) :: x_sigs
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_s
character(:),allocatable :: x_nl
integer(8) :: x_pos
character(:),allocatable :: x_op
character(:),allocatable :: x_left
character(:),allocatable :: x_right
character(:),allocatable :: x_gate
character(:),allocatable :: x_test
x_s=g_strip(x_raw)
x_nl=fx_chr(10_8)
x_pos=g_split_op(x_s)
b_test=(merge(1_8,0_8,x_pos>=0_8)/=0_8)
if (b_test) then
x_op=g_operation(x_s,x_pos)
b_test=(merge(1_8,0_8,fx_equal(x_op,' and '))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_op,' or '))/=0_8)
end if
if (b_test) then
x_left=g_predicate(fx_piece(x_s,0_8,x_pos),x_env,x_sigs)
x_right=g_predicate(fx_piece(x_s,fx_math(1,x_pos,fx_len(x_op)),fx_len(x_s)),x_env,x_sigs)
x_gate='if (b_test) then'
b_test=(merge(1_8,0_8,fx_equal(x_op,' or '))/=0_8)
if (b_test) then
x_gate='if (.not.b_test) then'
end if
r_out=fx_join(fx_join(fx_join(fx_join(fx_join(x_left,x_gate),x_nl),x_right),'end if'),x_nl)
return
end if
else
b_test=(merge(1_8,0_8,g_prefix(x_s,'(')==1_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_s,fx_math(2,0_8,1_8)),')'))/=0_8)
if (.not.b_test) error stop 'assertion at line 475'
r_out=g_predicate(fx_piece(x_s,1_8,fx_math(2,fx_len(x_s),1_8)),x_env,x_sigs)
return
end if
end if
b_test=(merge(1_8,0_8,g_prefix(x_s,'not ')==1_8)/=0_8)
if (b_test) then
r_out=fx_join(fx_join(g_predicate(fx_piece(x_s,4_8,fx_len(x_s)),x_env,x_sigs),'b_test=.not.b_test'),x_nl)
return
end if
x_test=g_expression(x_s,x_env,x_sigs)
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_test,0_8),'i'))/=0_8)
if (.not.b_test) error stop 'assertion at line 480'
r_out=fx_join(fx_join(fx_join('b_test=(',fx_piece(x_test,1_8,fx_len(x_test))),'/=0_8)'),x_nl)
return
error stop 'function ended without return'
end function
recursive function g_range_expr(x_text,x_env,x_sigs) result(r_out)
implicit none
character(*),intent(in) :: x_text
character(*),intent(in) :: x_env
character(*),intent(in) :: x_sigs
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_arg
x_arg=g_expression(g_strip(x_text),x_env,x_sigs)
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_arg,0_8),'i'))/=0_8)
if (.not.b_test) error stop 'assertion at line 486'
r_out=fx_piece(x_arg,1_8,fx_len(x_arg))
return
error stop 'function ended without return'
end function
recursive function g_range_call(x_text,x_env,x_sigs) result(r_out)
implicit none
character(*),intent(in) :: x_text
character(*),intent(in) :: x_env
character(*),intent(in) :: x_sigs
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_clause
character(:),allocatable :: x_args
character(:),allocatable :: x_lo
character(:),allocatable :: x_step
integer(8) :: x_comma
character(:),allocatable :: x_hi
x_clause=g_strip(x_text)
b_test=(merge(1_8,0_8,g_prefix(x_clause,'range(')==1_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_clause,fx_math(2,0_8,1_8)),')'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 491'
x_args=g_strip(fx_piece(x_clause,6_8,fx_math(2,fx_len(x_clause),1_8)))
x_lo='0_8'
x_step='1_8'
x_comma=g_top(x_args,',')
b_test=(merge(1_8,0_8,x_comma>=0_8)/=0_8)
if (b_test) then
x_lo=g_range_expr(fx_piece(x_args,0_8,x_comma),x_env,x_sigs)
x_args=g_strip(fx_piece(x_args,fx_math(1,x_comma,1_8),fx_len(x_args)))
end if
x_comma=g_top(x_args,',')
b_test=(merge(1_8,0_8,x_comma>=0_8)/=0_8)
if (b_test) then
x_step=g_range_expr(fx_piece(x_args,fx_math(1,x_comma,1_8),fx_len(x_args)),x_env,x_sigs)
b_test=(merge(1_8,0_8,.not.fx_equal(x_step,'0_8'))/=0_8)
if (.not.b_test) error stop 'assertion at line 502'
x_args=g_strip(fx_piece(x_args,0_8,x_comma))
end if
x_hi=g_range_expr(x_args,x_env,x_sigs)
r_out=fx_join(fx_join(fx_join(fx_join(fx_join(fx_join('fx_range(',x_lo),','),x_hi),','),x_step),')')
return
error stop 'function ended without return'
end function
recursive function g_compile_block(x_fragment,x_sigs,x_head,x_first) result(r_out)
implicit none
character(*),intent(in) :: x_fragment
character(*),intent(in) :: x_sigs
character(*),intent(in) :: x_head
integer(8),intent(in) :: x_first
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_nl
character(:),allocatable :: x_page
character(:),allocatable :: x_env
character(:),allocatable :: x_parameters
character(:),allocatable :: x_header
character(:),allocatable :: x_expected
character(:),allocatable :: x_decls
character(:),allocatable :: x_statements
character(:),allocatable :: x_levels
integer(8) :: x_depth
integer(8) :: x_level
integer(8) :: x_row
character(:),allocatable :: x_stack
integer(8) :: x_pending
integer(8) :: x_seen_return
character(:),allocatable :: x_sig
character(:),allocatable :: x_declared
integer(8) :: x_begin
integer(8) :: x_end
type(fx_iterator) :: iter_532
character(:),allocatable :: x_raw
character(:),allocatable :: x_line
integer(8) :: x_indent
integer(8) :: x_branch
character(:),allocatable :: x_body
character(:),allocatable :: x_target
integer(8) :: x_cut
integer(8) :: x_tag
character(:),allocatable :: x_old
character(:),allocatable :: x_cursor
character(:),allocatable :: x_call
character(:),allocatable :: x_val
character(:),allocatable :: x_item
integer(8) :: x_eq
character(:),allocatable :: x_label
character(:),allocatable :: x_rhs
character(:),allocatable :: x_kind
character(:),allocatable :: x_action
x_nl=fx_chr(10_8)
x_page=fx_join((x_fragment),(fx_chr(10_8)))
x_env='|'
x_parameters='|'
x_header=''
x_expected=''
x_decls=fx_join('logical :: b_test',x_nl)
x_statements=''
x_levels=''
x_depth=(0_8)
x_level=(0_8)
x_row=x_first
x_stack=''
x_pending=(0_8)
x_seen_return=(0_8)
b_test=(merge(1_8,0_8,fx_len(x_head)>0_8)/=0_8)
if (b_test) then
x_depth=(4_8)
x_header=g_parse_header(x_head,3_8)
x_env=g_parse_header(x_head,4_8)
x_parameters=x_env
x_sig=g_parse_header(x_head,2_8)
x_expected=fx_at(x_sig,0_8)
end if
x_declared=x_env
x_begin=(0_8)
iter_532=fx_range(0_8,len(x_page,kind=8),1_8)
do
if (.not.fx_active(iter_532)) exit
x_end=fx_take(iter_532)
b_test=(merge(1_8,0_8,fx_byte_at(x_page,x_end)/=10_8)/=0_8)
if (b_test) then
cycle
end if
x_row=fx_math(1,x_row,1_8)
x_raw=g_note(fx_decode(fx_subbytes(x_page,x_begin,x_end)))
x_begin=fx_math(1,x_end,1_8)
x_line=g_strip(x_raw)
b_test=(merge(1_8,0_8,fx_len(x_line)==0_8)/=0_8)
if (b_test) then
cycle
end if
x_indent=fx_math(2,g_margin(x_raw),x_depth)
b_test=(merge(1_8,0_8,x_indent>=0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_math(5,x_indent,4_8)==0_8)/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 542'
x_level=fx_math(4,x_indent,4_8)
b_test=(merge(1_8,0_8,x_pending==1_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,x_level==fx_len(x_stack))/=0_8)
if (.not.b_test) error stop 'assertion at line 545'
x_pending=(0_8)
end if
x_branch=(0_8)
b_test=(merge(1_8,0_8,g_prefix(x_line,'elif ')==1_8)/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_line,'else:'))/=0_8)
end if
if (b_test) then
x_branch=(1_8)
end if
b_test=(merge(1_8,0_8,fx_math(1,x_level,x_branch)<=fx_len(x_stack))/=0_8)
if (.not.b_test) error stop 'assertion at line 550'
do
b_test=(merge(1_8,0_8,fx_len(x_stack)>fx_math(1,x_level,x_branch))/=0_8)
if (.not.b_test) exit
x_statements=fx_join(x_statements,g_close_stack(fx_at(x_stack,fx_math(2,0_8,1_8)),x_levels))
x_levels=g_pop_frame(x_levels)
x_env=g_pop_frame(x_env)
x_stack=fx_piece(x_stack,0_8,fx_math(2,fx_len(x_stack),1_8))
end do
x_body=''
x_target=''
b_test=(merge(1_8,0_8,x_branch==1_8)/=0_8)
if (b_test) then
x_env=g_pop_frame(x_env)
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_stack,fx_math(2,0_8,1_8)),'i'))/=0_8)
if (.not.b_test) error stop 'assertion at line 560'
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_line,fx_math(2,0_8,1_8)),':'))/=0_8)
if (.not.b_test) error stop 'assertion at line 561'
b_test=(merge(1_8,0_8,fx_equal(x_line,'else:'))/=0_8)
if (b_test) then
x_body='else'
x_stack=fx_join(fx_piece(x_stack,0_8,fx_math(2,fx_len(x_stack),1_8)),'e')
else
x_body=fx_join(fx_join(fx_join('else',x_nl),g_predicate(fx_piece(x_line,5_8,fx_math(2,fx_len(x_line),1_8)),x_env,x_sigs)),'if (b_test) then')
x_levels=fx_join(x_levels,'+')
end if
x_pending=(1_8)
else
b_test=(merge(1_8,0_8,g_prefix(x_line,'if ')==1_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_line,fx_math(2,0_8,1_8)),':'))/=0_8)
if (.not.b_test) error stop 'assertion at line 570'
x_body=fx_join(g_predicate(fx_piece(x_line,3_8,fx_math(2,fx_len(x_line),1_8)),x_env,x_sigs),'if (b_test) then')
x_levels=fx_join(x_levels,'@')
x_stack=fx_join(x_stack,'i')
x_pending=(1_8)
else
b_test=(merge(1_8,0_8,g_prefix(x_line,'for ')==1_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_line,fx_math(2,0_8,1_8)),':'))/=0_8)
if (.not.b_test) error stop 'assertion at line 576'
x_cut=fx_find(x_line,' in ')
b_test=(merge(1_8,0_8,x_cut>=5_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 578'
x_target=g_strip(fx_piece(x_line,4_8,x_cut))
x_tag=g_top(x_target,':')
b_test=(merge(1_8,0_8,x_tag>=0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(g_strip(fx_piece(x_target,fx_math(1,x_tag,1_8),fx_len(x_target))),'i64'))/=0_8)
if (.not.b_test) error stop 'assertion at line 582'
x_target=g_strip(fx_piece(x_target,0_8,x_tag))
end if
b_test=(merge(1_8,0_8,g_valid(x_target)==1_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(g_lookup(x_parameters,x_target),''))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 584'
x_old=g_lookup(x_declared,x_target)
b_test=(merge(1_8,0_8,fx_len(x_old)==0_8)/=0_8)
if (b_test) then
x_declared=g_register(x_declared,x_target,'i')
x_decls=fx_join(fx_join(fx_join(x_decls,'integer(8) :: x_'),x_target),x_nl)
else
b_test=(merge(1_8,0_8,fx_equal(x_old,'i'))/=0_8)
if (.not.b_test) error stop 'assertion at line 590'
end if
x_cursor=fx_join('iter_',fx_integer(x_row))
x_decls=fx_join(fx_join(fx_join(x_decls,'type(fx_iterator) :: '),x_cursor),x_nl)
x_call=g_range_call(fx_piece(x_line,fx_math(1,x_cut,4_8),fx_math(2,fx_len(x_line),1_8)),x_env,x_sigs)
x_body=fx_join(fx_join(fx_join(fx_join(fx_join(fx_join(fx_join(fx_join(fx_join(x_cursor,'='),x_call),x_nl),'do'),x_nl),'if (.not.fx_active('),x_cursor),')) exit'),x_nl)
x_body=fx_join(fx_join(fx_join(fx_join(fx_join(x_body,'x_'),x_target),'=fx_take('),x_cursor),')')
x_levels=fx_join(x_levels,'@')
x_stack=fx_join(x_stack,'w')
x_pending=(1_8)
else
b_test=(merge(1_8,0_8,g_prefix(x_line,'while ')==1_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_line,fx_math(2,0_8,1_8)),':'))/=0_8)
if (.not.b_test) error stop 'assertion at line 600'
x_body=fx_join(fx_join(fx_join('do',x_nl),g_predicate(fx_piece(x_line,6_8,fx_math(2,fx_len(x_line),1_8)),x_env,x_sigs)),'if (.not.b_test) exit')
x_levels=fx_join(x_levels,'@')
x_stack=fx_join(x_stack,'w')
x_pending=(1_8)
else
b_test=(merge(1_8,0_8,fx_equal(x_line,'break'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(x_line,'continue'))/=0_8)
end if
if (b_test) then
b_test=(merge(1_8,0_8,fx_find(x_stack,'w')>=0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 606'
x_body='exit'
b_test=(merge(1_8,0_8,fx_equal(x_line,'continue'))/=0_8)
if (b_test) then
x_body='cycle'
end if
else
b_test=(merge(1_8,0_8,g_prefix(x_line,'assert ')==1_8)/=0_8)
if (b_test) then
x_body=fx_join(fx_join(fx_join(g_predicate(fx_piece(x_line,7_8,fx_len(x_line)),x_env,x_sigs),'if (.not.b_test) error stop ''assertion at line '),fx_integer(x_row)),'''')
else
b_test=(merge(1_8,0_8,g_prefix(x_line,'return ')==1_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_len(x_head)>0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 613'
x_val=g_expression(fx_piece(x_line,7_8,fx_len(x_line)),x_env,x_sigs)
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_val,0_8),x_expected))/=0_8)
if (.not.b_test) error stop 'assertion at line 615'
x_body=fx_join(fx_join(fx_join('r_out=',fx_piece(x_val,1_8,fx_len(x_val))),x_nl),'return')
b_test=(merge(1_8,0_8,x_level==0_8)/=0_8)
if (b_test) then
x_seen_return=(1_8)
end if
else
b_test=(merge(1_8,0_8,g_prefix(x_line,'print(')==1_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_line,fx_math(2,0_8,1_8)),')'))/=0_8)
if (.not.b_test) error stop 'assertion at line 620'
x_item=g_expression(fx_piece(x_line,6_8,fx_math(2,fx_len(x_line),1_8)),x_env,x_sigs)
b_test=(merge(1_8,0_8,.not.fx_equal(fx_at(x_item,0_8),'v'))/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,.not.fx_equal(fx_at(x_item,0_8),'b'))/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 622'
x_body=fx_join('print *, ',fx_piece(x_item,1_8,fx_len(x_item)))
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_item,0_8),'s'))/=0_8)
if (b_test) then
x_body=fx_join('write(*,''(a)'') ',fx_piece(x_item,1_8,fx_len(x_item)))
end if
else
x_eq=g_top(x_line,'=')
b_test=(merge(1_8,0_8,x_eq>0_8)/=0_8)
if (b_test) then
x_label=g_strip(fx_piece(x_line,0_8,x_eq))
b_test=(merge(1_8,0_8,g_valid(x_label)==1_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 630'
b_test=(merge(1_8,0_8,fx_equal(g_lookup(x_parameters,x_label),''))/=0_8)
if (.not.b_test) error stop 'assertion at line 631'
x_rhs=g_expression(fx_piece(x_line,fx_math(1,x_eq,1_8),fx_len(x_line)),x_env,x_sigs)
x_kind=fx_at(x_rhs,0_8)
b_test=(merge(1_8,0_8,.not.fx_equal(x_kind,'v'))/=0_8)
if (.not.b_test) error stop 'assertion at line 634'
x_old=g_lookup(x_declared,x_label)
b_test=(merge(1_8,0_8,fx_equal(g_lookup(x_env,x_label),''))/=0_8)
if (b_test) then
x_env=g_register(x_env,x_label,x_kind)
end if
b_test=(merge(1_8,0_8,fx_len(x_old)==0_8)/=0_8)
if (b_test) then
x_declared=g_register(x_declared,x_label,x_kind)
x_decls=fx_join(fx_join(fx_join(fx_join(x_decls,g_type_name(x_kind,0_8)),' :: x_'),x_label),x_nl)
else
b_test=(merge(1_8,0_8,fx_equal(x_old,x_kind))/=0_8)
if (.not.b_test) error stop 'assertion at line 642'
end if
x_body=fx_join(fx_join(fx_join('x_',x_label),'='),fx_piece(x_rhs,1_8,fx_len(x_rhs)))
else
x_action=g_expression(x_line,x_env,x_sigs)
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_action,0_8),'v'))/=0_8)
if (.not.b_test) error stop 'assertion at line 646'
x_body=fx_piece(x_action,1_8,fx_len(x_action))
end if
end if
end if
end if
end if
end if
end if
end if
end if
b_test=(merge(1_8,0_8,x_pending==1_8)/=0_8)
if (b_test) then
x_env=fx_join(x_env,'@|')
b_test=(merge(1_8,0_8,fx_len(x_target)>0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_equal(g_lookup(x_env,x_target),''))/=0_8)
end if
if (b_test) then
x_env=g_register(x_env,x_target,'i')
end if
end if
x_statements=fx_join(fx_join(x_statements,x_body),x_nl)
end do
b_test=(merge(1_8,0_8,x_pending==0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 653'
do
b_test=(merge(1_8,0_8,fx_len(x_stack)>0_8)/=0_8)
if (.not.b_test) exit
x_statements=fx_join(x_statements,g_close_stack(fx_at(x_stack,fx_math(2,0_8,1_8)),x_levels))
x_levels=g_pop_frame(x_levels)
x_env=g_pop_frame(x_env)
x_stack=fx_piece(x_stack,0_8,fx_math(2,fx_len(x_stack),1_8))
end do
b_test=(merge(1_8,0_8,fx_len(x_head)>0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,x_seen_return==1_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 660'
x_statements=fx_join(fx_join(fx_join(fx_join(x_statements,'error stop ''function ended without return'''),x_nl),'end function'),x_nl)
end if
r_out=fx_join(fx_join(x_header,x_decls),x_statements)
return
error stop 'function ended without return'
end function
recursive function g_compile_unit(x_source,x_sigs,x_linked,x_module_only) result(r_out)
implicit none
character(*),intent(in) :: x_source
character(*),intent(in) :: x_sigs
character(*),intent(in) :: x_linked
integer(8),intent(in) :: x_module_only
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_nl
character(:),allocatable :: x_page
character(:),allocatable :: x_head
character(:),allocatable :: x_fragment
character(:),allocatable :: x_functions
integer(8) :: x_started
integer(8) :: x_offset
integer(8) :: x_row
integer(8) :: x_begin
integer(8) :: x_end
type(fx_iterator) :: iter_675
character(:),allocatable :: x_raw
character(:),allocatable :: x_line
character(:),allocatable :: x_program
x_nl=fx_chr(10_8)
x_page=fx_join((x_source),(fx_chr(10_8)))
x_head=''
x_fragment=''
x_functions=x_linked
x_started=(0_8)
x_offset=(0_8)
x_row=(0_8)
x_begin=(0_8)
iter_675=fx_range(0_8,len(x_page,kind=8),1_8)
do
if (.not.fx_active(iter_675)) exit
x_end=fx_take(iter_675)
b_test=(merge(1_8,0_8,fx_byte_at(x_page,x_end)/=10_8)/=0_8)
if (b_test) then
cycle
end if
x_row=fx_math(1,x_row,1_8)
x_raw=fx_decode(fx_subbytes(x_page,x_begin,x_end))
x_begin=fx_math(1,x_end,1_8)
x_line=g_strip(g_note(x_raw))
b_test=(merge(1_8,0_8,fx_len(x_line)>0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,g_margin(x_raw)==0_8)/=0_8)
end if
if (b_test) then
b_test=(g_prefix(x_line,'from ')/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,x_module_only==0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,x_started==0_8)/=0_8)
end if
if (b_test) then
b_test=(merge(1_8,0_8,fx_len(x_head)==0_8)/=0_8)
end if
if (.not.b_test) error stop 'assertion at line 684'
x_fragment=fx_join(x_fragment,x_nl)
cycle
end if
b_test=(merge(1_8,0_8,fx_len(x_head)>0_8)/=0_8)
if (b_test) then
x_functions=fx_join(x_functions,g_compile_block(x_fragment,x_sigs,x_head,x_offset))
x_fragment=''
x_head=''
x_offset=fx_math(2,x_row,1_8)
end if
b_test=(merge(1_8,0_8,g_prefix(x_line,'def ')==1_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,x_started==0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 693'
x_head=x_line
x_fragment=''
x_offset=x_row
cycle
end if
b_test=(merge(1_8,0_8,x_module_only==0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 698'
x_started=(1_8)
end if
b_test=(merge(1_8,0_8,fx_len(x_head)==0_8)/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,x_started==0_8)/=0_8)
end if
if (b_test) then
b_test=(merge(1_8,0_8,fx_len(x_line)==0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 701'
end if
x_fragment=fx_join(fx_join(x_fragment,x_raw),x_nl)
end do
b_test=(merge(1_8,0_8,fx_len(x_head)>0_8)/=0_8)
if (b_test) then
x_functions=fx_join(x_functions,g_compile_block(x_fragment,x_sigs,x_head,x_offset))
x_fragment=''
end if
b_test=(x_module_only/=0_8)
if (b_test) then
b_test=(merge(1_8,0_8,fx_len(x_functions)>0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 707'
r_out=x_functions
return
end if
x_program=fx_join(fx_join(fx_join(fx_join(fx_join('program stage',x_nl),'use seed_runtime'),x_nl),'implicit none'),x_nl)
x_program=fx_join(x_program,g_compile_block(x_fragment,x_sigs,'',x_offset))
b_test=(merge(1_8,0_8,fx_len(x_functions)>0_8)/=0_8)
if (b_test) then
x_program=fx_join(fx_join(fx_join(x_program,'contains'),x_nl),x_functions)
end if
r_out=fx_join(fx_join(x_program,'end program'),x_nl)
return
error stop 'function ended without return'
end function
recursive function g_file_root(x_path) result(r_out)
implicit none
character(*),intent(in) :: x_path
character(:),allocatable :: r_out
logical :: b_test
integer(8) :: x_last
x_last=fx_len(x_path)
do
b_test=(merge(1_8,0_8,x_last>0_8)/=0_8)
if (.not.b_test) exit
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_path,fx_math(2,x_last,1_8)),'/'))/=0_8)
if (.not.b_test) then
b_test=(merge(1_8,0_8,fx_equal(fx_at(x_path,fx_math(2,x_last,1_8)),fx_chr(92_8)))/=0_8)
end if
if (b_test) then
exit
end if
x_last=fx_math(2,x_last,1_8)
end do
r_out=fx_piece(x_path,0_8,x_last)
return
error stop 'function ended without return'
end function
recursive function g_reserve_names(x_declared,x_entries) result(r_out)
implicit none
character(*),intent(in) :: x_declared
character(*),intent(in) :: x_entries
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_remaining
character(:),allocatable :: x_seen
integer(8) :: x_stop
character(:),allocatable :: x_item
integer(8) :: x_split
x_remaining=fx_piece(x_entries,1_8,fx_len(x_entries))
x_seen=x_declared
do
b_test=(merge(1_8,0_8,fx_len(x_remaining)>0_8)/=0_8)
if (.not.b_test) exit
x_stop=fx_find(x_remaining,'|')
b_test=(merge(1_8,0_8,x_stop>0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 730'
x_item=fx_piece(x_remaining,0_8,x_stop)
x_split=fx_find(x_item,'=')
b_test=(merge(1_8,0_8,x_split>0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 733'
x_seen=g_register(x_seen,fx_piece(x_item,0_8,x_split),fx_piece(x_item,fx_math(1,x_split,1_8),fx_len(x_item)))
x_remaining=fx_piece(x_remaining,fx_math(1,x_stop,1_8),fx_len(x_remaining))
end do
r_out=x_seen
return
error stop 'function ended without return'
end function
recursive function g_import_names(x_current,x_entries,x_fields) result(r_out)
implicit none
character(*),intent(in) :: x_current
character(*),intent(in) :: x_entries
character(*),intent(in) :: x_fields
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_remaining
character(:),allocatable :: x_visible
integer(8) :: x_comma
character(:),allocatable :: x_id
character(:),allocatable :: x_signature
x_remaining=g_strip(x_fields)
b_test=(merge(1_8,0_8,fx_len(x_remaining)>0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 740'
x_visible=x_current
do
b_test=(merge(1_8,0_8,fx_len(x_remaining)>0_8)/=0_8)
if (.not.b_test) exit
x_comma=fx_find(x_remaining,',')
b_test=(merge(1_8,0_8,x_comma<0_8)/=0_8)
if (b_test) then
x_comma=fx_len(x_remaining)
end if
x_id=g_strip(fx_piece(x_remaining,0_8,x_comma))
b_test=(g_valid(x_id)/=0_8)
if (.not.b_test) error stop 'assertion at line 747'
x_signature=g_lookup(x_entries,x_id)
b_test=(merge(1_8,0_8,fx_len(x_signature)>0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 749'
x_visible=g_register(x_visible,x_id,x_signature)
b_test=(merge(1_8,0_8,x_comma==fx_len(x_remaining))/=0_8)
if (b_test) then
exit
end if
x_remaining=g_strip(fx_piece(x_remaining,fx_math(1,x_comma,1_8),fx_len(x_remaining)))
b_test=(merge(1_8,0_8,fx_len(x_remaining)>0_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 754'
end do
r_out=x_visible
return
error stop 'function ended without return'
end function
recursive function g_compile_program(x_source,x_path) result(r_out)
implicit none
character(*),intent(in) :: x_source
character(*),intent(in) :: x_path
character(:),allocatable :: r_out
logical :: b_test
character(:),allocatable :: x_directory
character(:),allocatable :: x_sigs
character(:),allocatable :: x_seen
character(:),allocatable :: x_functions
character(:),allocatable :: x_page
integer(8) :: x_begin
integer(8) :: x_end
type(fx_iterator) :: iter_764
character(:),allocatable :: x_line
integer(8) :: x_at
character(:),allocatable :: x_module_name
character(:),allocatable :: x_contents
character(:),allocatable :: x_entries
x_directory=g_file_root(x_path)
x_sigs=g_signatures(x_source)
x_seen=x_sigs
x_functions=''
x_page=fx_join((x_source),(fx_chr(10_8)))
x_begin=(0_8)
iter_764=fx_range(0_8,len(x_page,kind=8),1_8)
do
if (.not.fx_active(iter_764)) exit
x_end=fx_take(iter_764)
b_test=(merge(1_8,0_8,fx_byte_at(x_page,x_end)/=10_8)/=0_8)
if (b_test) then
cycle
end if
x_line=g_strip(g_note(fx_decode(fx_subbytes(x_page,x_begin,x_end))))
x_begin=fx_math(1,x_end,1_8)
b_test=(merge(1_8,0_8,fx_len(x_line)==0_8)/=0_8)
if (b_test) then
cycle
end if
b_test=(merge(1_8,0_8,g_prefix(x_line,'from ')==0_8)/=0_8)
if (b_test) then
exit
end if
x_at=fx_find(x_line,' import ')
b_test=(merge(1_8,0_8,x_at>5_8)/=0_8)
if (.not.b_test) error stop 'assertion at line 774'
x_module_name=g_strip(fx_piece(x_line,5_8,x_at))
b_test=(g_valid(x_module_name)/=0_8)
if (.not.b_test) error stop 'assertion at line 776'
x_contents=fx_read(fx_join(fx_join(x_directory,x_module_name),'.fplus'))
x_entries=g_signatures(x_contents)
x_seen=g_reserve_names(x_seen,x_entries)
x_sigs=g_import_names(x_sigs,x_entries,fx_piece(x_line,fx_math(1,x_at,8_8),fx_len(x_line)))
x_functions=fx_join(x_functions,g_compile_unit(x_contents,x_entries,'',1_8))
end do
r_out=g_compile_unit(x_source,x_sigs,x_functions,0_8)
return
error stop 'function ended without return'
end function
end program
