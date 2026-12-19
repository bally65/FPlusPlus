/* Bare-metal Cortex-M4 validation. No file or network I/O is used. */
extern void fplus(const float*,const float*,float*);
static float a[67],b[67],z[69];
static void start(void);
__attribute__((used,section(".vectors"))) const void *vectors[]={(void*)0x20020000,start};
static void host(unsigned action,const void *argument) {
  register unsigned r0 __asm("r0")=action;
  register const void *r1 __asm("r1")=argument;
  __asm volatile("bkpt #0xab" : "+r"(r0) : "r"(r1) : "memory");
}
static __attribute__((noinline,noreturn)) void test_math(void);
static void start(void) {
  *(volatile unsigned*)0xE000ED88 |= 0xF << 20;
  __asm volatile("dsb\nisb");
  // Keep the first floating-point load after the coprocessor is enabled.
  test_math();
}
static __attribute__((noinline,noreturn)) void test_math(void) {
  unsigned state=71,errors=0;
  for(int run=0;run<10;run++) {
    for(int i=0;i<67;i++) {
      state=1664525u*state+1013904223u;
      a[i]=((int)(state>>16)-32768)*0.000030517578125f;
      state=1664525u*state+1013904223u;
      b[i]=((int)(state>>16)-32768)*0.000030517578125f;
    }
    z[0]=21;z[68]=42;
    fplus(a,b,z+1);
    if(z[0]!=21 || z[68]!=42) errors++;
    for(int i=0;i<67;i++) {
      float want=(a[i]+b[i])*(a[i]-b[i])+0.125f;
      if(z[1+i]!=want) errors++;
    }
  }
  host(4,errors?"FAIL embedded\n":"PASS Cortex-M4 670 FP32 outputs and 20 guards\n");
  host(0x18,(void*)(errors?0x20023:0x20026));
  for(;;){}
}
