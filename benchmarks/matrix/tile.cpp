// C++ comparison compiled separately by Clang and GCC. No FMA contraction.
extern "C" void NAME(const float* __restrict x,const float* __restrict y,float* __restrict z) {
    constexpr int n=ORDER;
    for(int i=0;i<n;i+=8)for(int j=0;j<n;j+=8) {
        float tile[8][8]={};
        for(int k=0;k<n;++k) {
            for(int h=0;h<8;h++)for(int w=0;w<8;w++)tile[h][w]+=x[(i+h)*n+k]*y[k*n+j+w];
        }
        for(int h=0;h<8;h++)for(int w=0;w<8;w++)z[(i+h)*n+j+w]=tile[h][w];
    }
}
