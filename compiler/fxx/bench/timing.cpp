#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <vector>
#include <random>

template<class T> using kernel=void(int,const T*,const T*,T*);
extern "C" {
    kernel<float> hand32,fxx32,cpp32;
    kernel<double> hand64,fxx64,cpp64;
}

template<class T> void run(std::array<kernel<T>*,3> fn) {
    constexpr int n=4096,k=128,iters=80,rounds=15;
    std::mt19937 rng(21871);
    std::vector<T> x(n*k),y(k),expected(n),z(n);
    for(auto& v:x) v=(int(rng()%20001)-10000)/T(9973);
    for(auto& v:y) v=(int(rng()%20001)-10000)/T(9973);
    fn[0](n,x.data(),y.data(),expected.data());
    for(auto proc:fn) {
        std::fill(z.begin(),z.end(),T(-9999));
        proc(n,x.data(),y.data(),z.data());
        if(std::memcmp(expected.data(),z.data(),n*sizeof(T))!=0)std::exit(2);
    }
    using clock=std::chrono::steady_clock;
    std::array<std::array<double,rounds>,3> samples{};
    for(int i=0;i<rounds;++i){
        for(int j=0;j<3;++j){
            int id=(i+j)%3;
            auto start=clock::now();
            for(int t=0;t<iters;++t) fn[id](n,x.data(),y.data(),z.data());
            double us=std::chrono::duration<double,std::micro>(clock::now()-start).count()/iters;
            samples[id][i]=us;
            if(std::memcmp(expected.data(),z.data(),n*sizeof(T))!=0)std::exit(3);
        }
        std::printf("%zu,%d,%.4f,%.4f,%.4f\n",8*sizeof(T),i+1,samples[0][i],samples[1][i],samples[2][i]);
    }
    for(auto& a:samples)std::sort(a.begin(),a.end());
    std::fprintf(stderr,"FP%zu PASS %d elements. Median us: hand %.4f F++ %.4f C++ %.4f\n",
        sizeof(T)*8,n,samples[0][rounds/2],samples[1][rounds/2],samples[2][rounds/2]);
}
int main() {
    std::puts("bits,round,hand_us,fxx_us,cpp_us");
    run<float>({hand32,fxx32,cpp32});
    run<double>({hand64,fxx64,cpp64});
}
