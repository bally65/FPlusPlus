#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static double now(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts)) exit(1);
    return ts.tv_sec + ts.tv_nsec*1e-9;
}
int main(int argc, char **argv) {
    int64_t n = argc > 1 ? strtoll(argv[1], NULL, 10) : 50000000;
    if (n <= 0) return 2;
    double s = 0;
    double t = now();
    for (int64_t j = 0; j < n; ++j) {
        double x = (double)(j+1);
        s = s+1./(x*x);
    }
    printf("%.17g %.17g\n", s, now()-t);
    return 0;
}
