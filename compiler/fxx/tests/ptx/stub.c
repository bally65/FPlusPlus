/* Driver API test double for hosts without an NVIDIA device.
 * Exercise all pointer/size arguments and partial initialization cleanup.
 * Never link this object into a CUDA program. */
#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stddef.h>
static int retained, pushed, loaded, live, stage, mode;
static char ctx,mod,fn;
static void *memory[3];
static size_t bytes[3];
static void clean(void) {
    assert(!retained && !pushed && !loaded && !live);
}
static int fault(void) {
    ++stage;
    return stage==mode ? 900+stage : 0;
}
int cuInit(unsigned flags) {
    assert(!flags);
    clean();
    assert(atexit(clean)==0);
    stage=0;
    mode=getenv("FPP_MOCK_DRIVER_FAULT") ? atoi(getenv("FPP_MOCK_DRIVER_FAULT")) : 0;
    return fault();
}
int cuDeviceGet(int *out,int ordinal){
    assert(!ordinal);
    *out=13;
    return fault();
}
int cuDevicePrimaryCtxRetain(void **out,int device){
    assert(device==13);
    int rc=fault();
    if(!rc){retained=1;*out=&ctx;}
    return rc;
}
int cuDevicePrimaryCtxRelease_v2(int d) {
    assert(d==13 && retained && !pushed);
    retained=0;
    return fault();
}
int cuCtxPushCurrent_v2(void *c){
    assert(retained && c==&ctx);
    int rc=fault();
    if(!rc)pushed=1;
    return rc;
}
int cuCtxPopCurrent_v2(void **p){
    assert(pushed && !loaded);pushed=0;*p=&ctx;
    return fault();
}
int cuModuleLoad(void **out,const char *path){
    assert(pushed && strcmp(path,"map.ptx")==0);
    int rc=fault();
    if(!rc){loaded=1;*out=&mod;}
    return rc;
}
int cuModuleUnload(void *m){
    assert(m==&mod && loaded && !live);
    loaded=0;
    return fault();
}
int cuModuleGetFunction(void **out,void *m,const char *name){
    assert(m==&mod && loaded && strcmp(name,"fplus")==0);
    *out=&fn;
    return fault();
}
int cuMemAlloc_v2(uint64_t *out,size_t n){
    assert(loaded && live<3 && n==(live==1?13:13*97)*sizeof(float));
    int rc=fault();
    if(rc)return rc;
    memory[live]=malloc(n);
    assert(memory[live]);
    bytes[live]=n;
    *out=(uintptr_t)memory[live++];
    return 0;
}
int cuMemFree_v2(uint64_t buf){
    assert(live>0 && buf==(uintptr_t)memory[live-1]);
    free(memory[--live]);
    return fault();
}
int cuMemcpyHtoD_v2(uint64_t dst,const void *src,size_t n){
    assert(live>=1 && live<=2 && dst==(uintptr_t)memory[live-1] && n==bytes[live-1]);
    memcpy((void*)(uintptr_t)dst,src,n);
    return fault();
}
int cuMemcpyDtoH_v2(void *dst,uint64_t src,size_t n){
    assert(live==3 && src==(uintptr_t)memory[2] && n==bytes[2]);
    memcpy(dst,(void*)(uintptr_t)src,n);
    return fault();
}
int cuLaunchKernel(void *f,unsigned x,unsigned y,unsigned z,unsigned nx,unsigned ny,unsigned nz,
                   unsigned smem,void *stream,void **args,void **extra) {
    assert(f==&fn && x==10 && nx==128 && y==1 && z==1 && ny==1 && nz==1);
    assert(!stream && !smem && !extra && live==3);
    for(int i=0;i<3;i++)assert(*(uint64_t*)args[i]==(uintptr_t)memory[i]);
    int rc=fault();
    if(rc)return rc;
    float *a=memory[0],*b=memory[1],*r=memory[2];
    for(unsigned j=0;j<13*97;j++){
        float v=a[j]*.125f-b[j%13];
        r[j]=v>0?v:0;
    }
    return 0;
}
int cuCtxSynchronize(void){
    assert(live==3);
    return fault();
}
