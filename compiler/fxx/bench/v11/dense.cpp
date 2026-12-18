#include <Accelerate/Accelerate.h>
#include <cstddef>
template<int M>
static inline void tile(const float* __restrict x,const float* __restrict w,float* __restrict z) {
    for(int i=0;i<M;i+=8)
        for(int j=0;j<1024;j+=8) {
            float t[8][8]={};
            for(int k=0;k<1024;k++)
                for(int r=0;r<8;r++)
                    for(int c=0;c<8;c++)t[r][c]+=x[(i+r)*1024+k]*w[k*1024+j+c];
            for(int r=0;r<8;r++) for(int c=0;c<8;c++)z[(i+r)*1024+j+c]=t[r][c];
        }
}
extern "C" void cpp_part(const float* x,const float* w,float* z){tile<16>(x,w,z);}
extern "C" void cpp_full(const float* x,const float* w,float* z){tile<1024>(x,w,z);}
extern "C" void cpp_blas(const float* x,const float* w,float* z){
    cblas_sgemm(CblasRowMajor,CblasNoTrans,CblasNoTrans,1024,1024,1024,1,x,1024,w,1024,0,z,1024);
}
