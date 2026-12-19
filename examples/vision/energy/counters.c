/* Only the current process. No privileged power service, no PID argument. */
#include <sys/resource.h>
#include <libproc.h>
#include <mach/mach_time.h>
#include <stdint.h>
#include <unistd.h>

int64_t fpp_cpu_nj(void) {
    struct rusage_info_v6 info = {0};
    if (proc_pid_rusage(getpid(), RUSAGE_INFO_V6, (rusage_info_t *)&info) != 0)
        return -1;
    return info.ri_energy_nj <= INT64_MAX ? (int64_t)info.ri_energy_nj : -1;
}

int64_t fpp_uptime_ns(void) {
    mach_timebase_info_data_t base;
    if (mach_timebase_info(&base) != KERN_SUCCESS || !base.denom) return -1;
    return (int64_t)((__uint128_t)mach_absolute_time()*base.numer/base.denom);
}

int32_t fpp_until(int64_t ns) {
    mach_timebase_info_data_t base;
    if (ns<0 || mach_timebase_info(&base) != KERN_SUCCESS || !base.numer) return -1;
    uint64_t when=(uint64_t)((__uint128_t)ns*base.denom/base.numer);
    if (mach_absolute_time()>=when) return 1;
    while (mach_absolute_time()<when) {
        kern_return_t rc=mach_wait_until(when);
        if (rc!=KERN_SUCCESS && rc!=KERN_ABORTED) return -1;
    }
    return 0;
}
