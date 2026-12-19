#include <stdint.h>
#include <time.h>

int64_t fpp_thread_ns(void) {
    return (int64_t)clock_gettime_nsec_np(CLOCK_THREAD_CPUTIME_ID);
}
