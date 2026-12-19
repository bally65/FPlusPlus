/* Test fixture for the caller side. C owns the opaque object and borrowed text. */
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
#include <stdlib.h>
struct Pair { int32_t number; double amount; };
struct Pair pair_step(struct Pair p, int32_t (*out)(int32_t)) {
    p.number = out(p.number);
    p.amount += 0.125;
    return p;
}
double c_dot(const double *x, size_t n) {
    double z = 0;
    for (size_t i=0; i<n; ++i) z += x[i]*x[i];
    return z;
}
int64_t byte_sum(const unsigned char *s, size_t n) {
    int64_t sum = 0;
    for (size_t i=0; i<n; ++i) sum += s[i];
    return sum;
}
const char *message(const char *s) {
    return strcmp(s,"台灣") == 0 ? "你好，F++" : "unknown";
}
const char *absent(void) {return NULL;}
void *init_count(int64_t n) {
    int64_t *z = malloc(sizeof(*z));
    if(z) *z=n;
    return z;
}
int64_t payload(void *p) {return p ? *(int64_t *)p : -1;}
void destroy(void *p) {free(p);}

struct Work {int64_t a,b,c,d;};
struct Triple {double x,y,z;};
struct Work large_by_value(struct Work w, int64_t (*sum)(struct Work)) {
    int64_t v=sum(w);
    w.a=9000;w.b=v;w.c=3000;
    return w;
}
struct Triple real_hfa(struct Triple p) {
    p.x+=p.z;
    return p;
}
