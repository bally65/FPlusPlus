/* Report process high water, never interpret this as a per-line allocation. */
#include <sys/resource.h>
#include <stdint.h>
int64_t fpp_peak_resident(void){
    struct rusage usage;
    if (getrusage(RUSAGE_SELF,&usage)) return -1;
#ifdef __APPLE__
    return (int64_t)usage.ru_maxrss;
#else
    return 1024*(int64_t)usage.ru_maxrss;
#endif
}
