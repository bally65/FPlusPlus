/* Standalone Windows PE validation executable. Exit 23 is a deliberate
   negative control. The only code under test is generated from step.fplus. */
typedef unsigned long long u64;
typedef unsigned int u32;
int _fltused=0;
static double u[257],previous[255],cfl[255],loss[255],out[257];
extern void fplus(const double *,const double *,const double *,const double *,double *);
static const u64 digests[10]={
    0xb8a7d3ccb8d20e3cULL,0x4f02a699578203ecULL,0xf1972046ca13967fULL,0x66856f03fb35e375ULL,
    0x323a7c33c314db03ULL,0x2a292ccb059a9018ULL,0xbed98057e6c41a48ULL,0x244558c6748bdf7bULL,
    0x126b25ab7ed8d26dULL,0xe1457d1451fcd921ULL};
int run(void) {
    for(u32 seed=1;seed<=10;seed++) {
        u32 state=seed;
        for(int j=0;j<255;j++) {
            state=state*1664525u+1013904223u;
            u[j+1]=previous[j]=((int)(state>>16)-32768)/32768.0;
            cfl[j]=.140625;
            loss[j]=.0001220703125;
        }
        out[0]=30.0;
        out[256]=50.0;
        u64 hash=14695981039346656037ULL;
        for(int step=0;step<1024;step++) {
            fplus(u,previous,cfl,loss,out+1);
            if(out[0]!=30.0 || out[256]!=50.0) return 24;
            for(int j=0;j<255;j++) {
                union {double real; u64 bits;} n;
                n.real=out[1+j];
                hash=(hash^n.bits)*1099511628211ULL;
                previous[j]=u[j+1];
                u[j+1]=n.real;
            }
        }
#ifdef CONTROL
        if(seed==10) hash^=1;
#endif
        if(hash!=digests[seed-1])return 23;
    }
    return 0;
}
