// Orchestrate single-threaded native reference kernels. No F++ runtime.
#define ACCELERATE_NEW_LAPACK
#include <Accelerate/Accelerate.h>
#include <fftw3.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>
using Vec=std::vector<double>;
using Timer=std::chrono::steady_clock;
using Stamp=Timer::time_point;
static double seconds(Stamp start){return std::chrono::duration<double>(Timer::now()-start).count();}
static void require(bool b){if(!b)throw std::runtime_error("reference check failed");}
static int repeats;

extern "C" {
void reference_csr(int,const long*,const int*,const double*,const double*,double*);
void reference_stencil(int,const double*,double*);
int reference_cg(int,const long*,const int*,const double*,const double*,double*,int);
void reference_spd(int,const double*,const double*,const double*,double*);
void reference_dense(int,const double*,const double*,double*);
void reference_wave(int,int,double,double*);
}

static Vec load(const char *name, size_t count){
    auto f=std::fopen(name,"r");
    require(f!=nullptr);
    Vec x(count);
    for(auto& v:x){
        require(std::fscanf(f,"%lf",&v)==1&&std::isfinite(v));
        int c=std::fgetc(f);
        require(c==',' || c=='\n' || c==EOF);
    }
    require(std::fclose(f)==0);
    return x;
}
static void report(const std::string& label,double setup){
    std::printf("setup_%s %.17g\n",label.c_str(),setup);
}
template<class Kernel>
static void test(const std::string& label,int n,Vec& result,Kernel kernel){
    auto t=Timer::now();
    double warm=kernel();
    double first=seconds(t);
    require(std::isfinite(warm));
    const int count=n*repeats;
    double checksum=0;
    t=Timer::now();
    for(int i=0;i<count;i++){
        checksum+=kernel();
        // Consume all stores before the next call without timing a full reduction.
        __asm__ __volatile__("" : : "r"(result.data()) : "memory");
    }
    double elapsed=seconds(t);
    require(std::isfinite(checksum));
    std::printf("%s %.17g %.17g %d %.17g\n",label.c_str(),first,elapsed,count,checksum);
    auto f=std::fopen((label+".out").c_str(),"wx");
    require(f!=nullptr);
    for(auto v:result){
        require(std::isfinite(v));
        std::fprintf(f,"%.17g\n",v);
    }
    require(std::fclose(f)==0);
}

static void measure_fft(std::string label,const Vec& sample,int inner){
    int n=int(sample.size()/2);
    Vec x(sample),y(sample.size());
    for(unsigned plan_flags : {FFTW_ESTIMATE,FFTW_MEASURE}){
        std::string name=label+(plan_flags==FFTW_MEASURE?"_fftw":"_estimate");
        auto start=Timer::now();
        auto plan=fftw_plan_dft_1d(n,reinterpret_cast<fftw_complex *>(x.data()),
                    reinterpret_cast<fftw_complex *>(y.data()),FFTW_FORWARD,plan_flags);
        require(plan!=nullptr);
        report(name,seconds(start));
        std::copy(sample.begin(),sample.end(),x.begin());
        test(name,inner,y,[&](){fftw_execute(plan);return y[0];});
        require(x==sample);
        fftw_destroy_plan(plan);
    }
    if(n==1024){
        auto start=Timer::now();
        FFTSetupD setup=vDSP_create_fftsetupD(10,FFT_RADIX2);
        require(setup!=nullptr);
        Vec temp(2*n);
        DSPDoubleSplitComplex z={temp.data(),temp.data()+n};
        report("fft_vdsp",seconds(start));
        test("fft_vdsp",inner,y,[&](){
            vDSP_ctozD(reinterpret_cast<const DSPDoubleComplex *>(x.data()),2,&z,1,n);
            vDSP_fft_zipD(setup,&z,1,10,FFT_FORWARD);
            vDSP_ztocD(&z,1,reinterpret_cast<DSPDoubleComplex *>(y.data()),2,n);
            return y[0];
        });
        vDSP_destroy_fftsetupD(setup);
    }
}

struct Matrix {
    int n;
    std::vector<long> row;
    std::vector<int> col;
    Vec val;
    explicit Matrix(int count):n(count){
        for(int i=0;i<n;++i) {
            row.push_back(long(val.size()));
            for(int j=std::max(0,i-1);j<=std::min(n-1,i+1);++j){
                col.push_back(j);
                val.push_back(i==j?2.0:-1.0);
            }
        }
        row.push_back(long(val.size()));
    }
};
static void sparse_cases(Vec& x){
    int n=int(x.size());
    Matrix a(n);
    Vec y(n);
    test("spmv_csr",32,y,[&](){
        reference_csr(n,a.row.data(),a.col.data(),a.val.data(),x.data(),y.data());
        return y[0];
    });
    // This matrix is symmetric, so CSR and CSC have identical contents.
    SparseMatrixStructure structure{};
    structure.rowCount=n;
    structure.columnCount=n;
    structure.columnStarts=a.row.data();
    structure.rowIndices=a.col.data();
    structure.blockSize=1;
    structure.attributes.kind=SparseOrdinary;
    SparseMatrix_Double m{structure,a.val.data()};
    DenseVector_Double xx{n,x.data()},yy{n,y.data()};
    test("spmv_sparse",32,y,[&](){SparseMultiply(m,xx,yy);return y[0];});
    test("spmv_stencil",128,y,[&](){reference_stencil(n,x.data(),y.data());return y[0];});
}

static double relative_error(const Vec& y,const Vec& rhs,Vec& work){
    int n=int(y.size());
    reference_stencil(n,y.data(),work.data());
    for(int j=0;j<n;++j)work[j]-=rhs[j];
    return cblas_dnrm2(n,work.data(),1);
}
static void solve_positive(Vec& b){
    int n=int(b.size()),one=1,info=0;
    Matrix a(n);
    Vec x(n),work(n);
    const double tol=1.e-10*cblas_dnrm2(n,b.data(),1);
    for(int specialized:{0,1}){
        test(specialized?"cg_stencil":"cg_csr",8,x,[&](){
            require(reference_cg(n,a.row.data(),a.col.data(),a.val.data(),b.data(),x.data(),specialized)>0);
            return x[0];
        });
        require(relative_error(x,b,work)<=tol);
    }
    auto t=Timer::now();
    Vec d(n,2.0),e(n-1,-1.0);
    dpttrf_(&n,d.data(),e.data(),&info);
    require(info==0);
    report("spd_lapack",seconds(t));
    test("spd_lapack",128,x,[&](){
        std::copy(b.begin(),b.end(),x.begin());
        dpttrs_(&n,&one,d.data(),e.data(),x.data(),&n,&info);
        require(info==0);
        double r=relative_error(x,b,work);
        require(r<=tol);
        return r;
    });
    test("spd_native",128,x,[&](){
        reference_spd(n,d.data(),e.data(),b.data(),x.data());
        double r=relative_error(x,b,work);
        require(r<=tol);
        return r;
    });
}

static void solve_general(const Vec& a,const Vec& b){
    int n=int(b.size()),one=1,info=0;
    Vec x(n),lu(n*n),work(n);
    std::vector<int> pivots(n);
    auto residual=[&](){
        std::copy(b.begin(),b.end(),work.begin());
        cblas_dgemv(CblasRowMajor,CblasNoTrans,n,n,1.,a.data(),n,x.data(),1,-1.,work.data(),1);
        double r=cblas_dnrm2(n,work.data(),1);
        require(r<1.e-10);
        return r;
    };
    test("dense_lapack",8,x,[&](){
        vDSP_mtransD(a.data(),1,lu.data(),1,n,n);
        std::copy(b.begin(),b.end(),x.begin());
        dgesv_(&n,&one,lu.data(),&n,pivots.data(),x.data(),&n,&info);
        require(info==0);
        return residual();
    });
    test("dense_native",8,x,[&](){
        reference_dense(n,a.data(),b.data(),x.data());
        return residual();
    });
}

static void simulate(){
    constexpr int n=31,m=2048;
    constexpr double dt=1./64;
    Vec out(4*m),x(m),y(m+2);
    auto start=Timer::now();
    auto plan=fftw_plan_dft_r2c_1d(m,x.data(),reinterpret_cast<fftw_complex*>(y.data()),FFTW_MEASURE);
    require(plan!=nullptr);
    report("wave_fftw",seconds(start));
    test("wave_native",2,out,[&](){
        reference_wave(n,m,dt,out.data());
        double energy=0.0,delta=0.0;
        for(int j=0;j<m;++j){
            x[j]=out[4*j+1];
            energy=std::max(energy,std::abs(out[4*j+3]));
            delta=std::max(delta,std::abs(out[4*j+1]-out[4*j+2]));
        }
        fftw_execute(plan);
        double high=-1;
        int peak=-1;
        for(int j=0;j<=m/2;++j){
            double p=(y[2*j]*y[2*j]+y[2*j+1]*y[2*j+1])/m;
            if(p>high){high=p;peak=j;}
        }
        require(peak/(m*dt)==.5&&energy<.001&&delta<.1);
        return energy;
    });
    fftw_destroy_plan(plan);
}
int main(int argc,char**argv){
    repeats=argc==2?std::atoi(argv[1]):1;
    require(repeats>0&&repeats<=10000);
    measure_fft("fft",load("power.csv",2048),128);
    measure_fft("prime",load("prime.csv",2018),16);
    auto x=load("spmv.csv",4095);
    sparse_cases(x);
    auto b=load("b.csv",127);
    solve_positive(b);
    solve_general(load("dense.csv",80*80),load("rhs.csv",80));
    simulate();
    auto left=load("m1.csv",256*256),right=load("m2.csv",256*256);
    Vec c(256*256);
    test("mm_blas",4,c,[&](){
        cblas_dgemm(CblasRowMajor,CblasNoTrans,CblasNoTrans,256,256,256,1.0,
                    left.data(),256,right.data(),256,0.0,c.data(),256);
        return c[0];
    });
    fftw_cleanup();
}
