#include <Accelerate/Accelerate.h>
#include <cstdint>
// The same packed weight stripes and outer scheduler as the F++ worker.
extern "C" void cpp16(const float* __restrict a,const float* __restrict b,float* __restrict y){
  for(int i=0;i<16;i+=8)
    for(int j=0;j<NOUT;j+=8){
      float t[8][8]={};
      for(int k=0;k<KIN;++k){
        const float *w=b+j*KIN+k*8;
        for(int r=0;r<8;++r)
          for(int c=0;c<8;++c)t[r][c]+=a[(i+r)*KIN+k]*w[c];
      }
      for(int r=0;r<8;++r)
        for(int c=0;c<8;++c)y[(i+r)*NOUT+j+c]=t[r][c];
    }
}
extern "C" void blas(const float* x,const float* w,float* y){
  cblas_sgemm(CblasRowMajor,CblasNoTrans,CblasNoTrans,ROWS,NOUT,KIN,1,x,KIN,w,NOUT,0,y,NOUT);
}
