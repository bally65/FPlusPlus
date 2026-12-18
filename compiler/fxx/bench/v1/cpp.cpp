#define JOIN0(a,b) a##b
#define JOIN(a,b) JOIN0(a,b)
#define API(name) JOIN(PREFIX,name)
template<class T, int N, int R=4, int W=16>
static inline void blocked(const T* __restrict x, const T* __restrict y, T* __restrict z) {
  for(int r=0;r<N;r+=R)
    for(int j=0;j<N;j+=W) {
      T t[R][W]={};
      for(int k=0;k<N;++k) {
        const T* b=y+k*N+j;
        for(int row=0;row<R;++row) {
          const T a=x[(r+row)*N+k];
          for(int col=0;col<W;++col) t[row][col]+=a*b[col];
        }
      }
      for(int row=0;row<R;++row)
        for(int col=0;col<W;++col) z[(r+row)*N+j+col]=t[row][col];
    }
}
template<class T, int N>
static inline void rows(const T* __restrict x,const T* __restrict y,T* __restrict z) {
  for(int i=0;i<N;++i) {
    for(int j=0;j<N;++j) z[i*N+j]=0;
    for(int k=0;k<N;++k) {
      const T a=x[i*N+k];
      for(int j=0;j<N;++j) z[i*N+j]+=a*y[k*N+j];
    }
  }
}
extern "C" {
void API(map)(const float* __restrict x,const float* __restrict y,float* __restrict z) {
  for(int i=0;i<65539;++i) { float s=1.25f*x[i]-.75f*y[i]+.125f;z[i]=s>0?s:0; }
}
void API(dot)(const float* __restrict x,const float* __restrict y,float* __restrict z) {
  float s=0;
  for(int i=0;i<65539;++i) s+=x[i]*y[i];
  *z=s;
}
void API(gemm32)(const float* x,const float* y,float* z) {blocked<float,128>(x,y,z);}
void API(gemm64)(const double* x,const double* y,double* z) {blocked<double,96>(x,y,z);}
void API(row32)(const float* x,const float* y,float* z) {rows<float,128>(x,y,z);}
void API(row64)(const double* x,const double* y,double* z) {rows<double,96>(x,y,z);}
void API(alt32)(const float* x,const float* y,float* z) {blocked<float,128,8,8>(x,y,z);}
void API(alt64)(const double* x,const double* y,double* z) {blocked<double,96,2,16>(x,y,z);}
}
