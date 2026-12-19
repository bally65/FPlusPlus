subroutine fpp_profile_resume(i)
  integer,intent(in)::i
  integer(8) now
  call system_clock(now)
  if(fp_last>0)fp_ticks(fp_last)=fp_ticks(fp_last)+(now-fp_previous)
  if(fp_sampling=="1".and.fp_last>0)fp_memory(fp_last)=max(fp_memory(fp_last),fp_rss())
  fp_last=i
  fp_previous=now
end subroutine

subroutine fpp_profile_enter(i)
  integer,intent(in)::i
  call fpp_profile_resume(i)
  fp_hits(i)=fp_hits(i)+1
end subroutine

subroutine fpp_profile_end()
  integer(8) now,rate
  integer fd,rc,j
  character(4096) path
  call system_clock(now,rate)
  if(fp_last>0)fp_ticks(fp_last)=fp_ticks(fp_last)+(now-fp_previous)
  if(fp_sampling=="1".and.fp_last>0)fp_memory(fp_last)=max(fp_memory(fp_last),fp_rss())
  if(rate<=0)error stop "no monotonic clock"
  call get_environment_variable("FPP_PROFILE_OUTPUT",path,status=rc)
  if(rc/=0.or.len_trim(path)==0)error stop "missing profile output"
  open(newunit=fd,file=trim(path),status='new',action='write',iostat=rc)
  if(rc/=0)error stop "cannot create profile, choose a new path"
  write(fd,'(a)',advance='no')"source"//achar(9)//"line"//achar(9)//"hits"//achar(9)//"self_ns"
  if(fp_sampling=="1")write(fd,'(a)',advance='no')achar(9)//"process_peak_bytes"
  write(fd,'(a)')""
  do j=1,size(fp_hits)
    if(fp_lines(j)==0)cycle
    write(fd,'(a,3(a,i0))',advance='no')trim(fp_files(fp_sources(j))),achar(9),fp_lines(j),achar(9),fp_hits(j),achar(9), &
                  nint(real(fp_ticks(j),8)*1.0e9_8/real(rate,8),8)
    if(fp_sampling=="1")write(fd,'(a,i0)',advance='no')achar(9),fp_memory(j)
    write(fd,'(a)')""
  end do
  close(fd,iostat=rc)
  if(rc/=0)error stop "unable to finish profile"
end subroutine
