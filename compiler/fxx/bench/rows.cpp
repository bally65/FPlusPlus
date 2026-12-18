template<class T, int K>
static inline void rows(int n,const T* __restrict x,const T* __restrict y,T* __restrict z) {
    for(int row=0;row<n;++row) {
        T s=0;
        for(int j=0;j<K;++j) s+=x[row*K+j]*y[j];
        z[row]=s;
    }
}
extern "C" void cpp32(int n,const float* x,const float* y,float* z){rows<float,128>(n,x,y,z);}
extern "C" void cpp64(int n,const double* x,const double* y,double* z){rows<double,128>(n,x,y,z);}
