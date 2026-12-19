#include <stdio.h>
#include <stdint.h>
#include <limits.h>
#include <assert.h>
#include "fpp_abi.h"
int main(void) {
    fpp_Pair p={41,2.25};
    fpp_Pair out=fpp_adjust(p,0.75);
    assert(p.field_number==41 && out.field_number==42 && out.field_amount==3.0);
    assert(fpp_letters("臺灣🙂")==3 && fpp_letters("")==0);
    assert(fpp_total(INT32_MAX,2)==2147483649LL);
    puts("ffi-export-pass");
    return 0;
}
