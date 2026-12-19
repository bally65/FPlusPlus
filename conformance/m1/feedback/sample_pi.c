#define _POSIX_C_SOURCE 200809L
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static double now(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts)) exit(1);
    return (double)ts.tv_sec + ts.tv_nsec*1e-9;
}
static double draw(uint64_t *state) {
    uint64_t s = *state;
    s ^= s << 13;
    s ^= s >> 7;
    s ^= s << 17;
    *state = s;
    return (double)(s >> 38);
}
int main(int argc, char **argv) {
    int64_t n = argc > 1 ? strtoll(argv[1], NULL, 10) : 50000000;
    uint64_t state = argc > 2 ? strtoull(argv[2], NULL, 10) : UINT64_C(88172645463325252);
    if (n < 1 || !state) return 2;
    int64_t inside = 0, last;
    double start = now();
    for (int64_t i = 0; i < n; ++i) {
        double x = draw(&state);
        double y = draw(&state);
        if (x*x + y*y < 0x1p52) ++inside;
    }
    double elapsed = now() - start;
    memcpy(&last, &state, sizeof last);
    printf("%" PRId64 " %" PRId64 " %.17g %.17g\n", inside, last, 4.*inside/n, elapsed);
    return 0;
}
