// Comparison kernels only. The compiler and timed F++ kernels use Fortran.
#include "../../compiler/fxx/bench/v1/cpp.cpp"
template<int M,int K,int N>
static inline void gemm(const float* __restrict a,const float* __restrict b,float* __restrict c) {
    for(int i=0;i<M;i++){
        for(int j=0;j<N;j++) c[i*N+j]=0;
        for(int k=0;k<K;k++){
            float left=a[i*K+k];
            for(int j=0;j<N;j++) c[i*N+j]+=left*b[k*N+j];
        }
    }
}
extern "C" {
void API(map64)(const double* __restrict a,const double* __restrict b,double* __restrict c) {
    for(int i=0;i<32771;i++) c[i]=(a[i]+b[i])*(a[i]-b[i]);
}
void API(gemm_tail)(const float* a,const float* b,float* c){gemm<31,47,35>(a,b,c);}
void API(batch)(const float* a,const float* b,float* c){gemm<504,48,35>(a,b,c);}
void API(bias)(const float* __restrict a,const float* __restrict b,float* __restrict c){
    for(int i=0;i<512;i++) for(int j=0;j<129;j++){
        float x=a[i*129+j]+b[j];
        c[i*129+j]=x>0?x:0;
    }
}
void API(permute)(const float* __restrict a,const float* __restrict b,float* __restrict c){
    for(int l=0;l<8;l++)for(int i=0;i<32;i++)for(int j=0;j<35;j++){
        int p=l*32*35+j*32+i;
        c[p]=a[l*32*35+i*35+j]+b[p];
    }
}
}
#ifdef USE_ACCELERATE
#include <Accelerate/Accelerate.h>
#define SG(F,M,N,K) void F(const float* a,const float* b,float* c) { \
  cblas_sgemm(CblasRowMajor,CblasNoTrans,CblasNoTrans,M,N,K,1,a,K,b,N,0,c,N); }
extern "C" {
SG(apple_gemm32,128,128,128)
SG(apple_gemm_tail,31,35,47)
SG(apple_batch,504,35,48)
void apple_gemm64(const double* a,const double* b,double* c) {
  cblas_dgemm(CblasRowMajor,CblasNoTrans,CblasNoTrans,96,96,96,1,a,96,b,96,0,c,96);
}
}
#endif
