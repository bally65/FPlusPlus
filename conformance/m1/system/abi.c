#include <stdint.h>
int64_t m1_bump(int64_t a) { return a == INT64_MAX ? a : a + 1; }
int64_t m1_transform(int64_t (*f)(int64_t), int64_t x) { return f(x); }
