/* Independent caller for a precompiled F++ step kernel. All arrays are disjoint.
   The deterministic generator uses exact binary fractions, preserving signed arithmetic. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <math.h>
#include <stdlib.h>
#include <inttypes.h>

extern void fplus(const double *u, const double *before, const double *r,
                  const double *loss, double *next);
static uint32_t state;
static double draw(void) {
    state = 1664525u*state + 1013904223u;
    return ((double)(state >> 16)-32768.0)/32768.0;
}
static uint64_t mix(uint64_t hash, double x) {
    uint64_t u;
    memcpy(&u,&x,8);
    hash^=u;
    return hash*UINT64_C(1099511628211);
}
int main(int argc,char **argv) {
    double u[257]={0},prev[255],coef[255],drag[255],out[257];
    state=argc>1?(uint32_t)atoi(argv[1]):1;
    uint64_t hash=UINT64_C(14695981039346656037);
    for (int i=0;i<255;i++) {
        u[i+1]=prev[i]=draw();
        coef[i]=0.140625;
        drag[i]=0.0001220703125;
    }
    out[0]=30; out[256]=50;
    for(int t=0;t<1024;t++) {
        fplus(u,prev,coef,drag,out+1);
        if(out[0]!=30 || out[256]!=50) return 3;
        for(int i=0;i<255;i++) {
            double middle=u[i+1]+u[i+1];
            double exact=(middle-(1-drag[i])*prev[i]+coef[i]*(u[i]-middle+u[i+2]))/(1+drag[i]);
            if(!isfinite(out[i+1]) || memcmp(&exact,&out[i+1],8)) return 2;
            hash=mix(hash,out[i+1]);
        }
        memcpy(prev,u+1,sizeof(prev));
        memcpy(u+1,out+1,sizeof(prev));
    }
    printf("PASS %016" PRIx64 " 261120\n",hash);
    return 0;
}
