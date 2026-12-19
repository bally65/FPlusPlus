/* macOS ABI glue. The versioned LAPACK entry point is chosen by the SDK
   header. Computation and plan ownership are in accelerate.f90. */
#define ACCELERATE_NEW_LAPACK
#include <Accelerate/Accelerate.h>
#include <pthread.h>
#include <stdlib.h>

static pthread_mutex_t fpp_science_mutex = PTHREAD_MUTEX_INITIALIZER;

void fpp_lock_fft(void) {
    if (pthread_mutex_lock(&fpp_science_mutex) != 0) abort();
}

void fpp_unlock_fft(void) {
    if (pthread_mutex_unlock(&fpp_science_mutex) != 0) abort();
}

int fpp_dgesv(int n, double *a, int *pivots, double *b) {
    int one = 1, info = -1;
    dgesv_(&n, &one, a, &n, pivots, b, &n, &info);
    return info;
}

int fpp_dptsv(int n, double *d, double *off_diagonal, double *b) {
    int one = 1, info = -1;
    dptsv_(&n, &one, d, off_diagonal, b, &n, &info);
    return info;
}
