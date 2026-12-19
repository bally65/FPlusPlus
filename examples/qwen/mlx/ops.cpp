// Optional C bridge to the public MLX C++ array API. This file owns MLX
// objects. Layer order, dataflow, cache positions and decoding live in F++.
#include <mlx/mlx.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <optional>
#include <string>
#include <unordered_map>
#include <vector>

namespace mx = mlx::core;
using A = mx::array;
using Matrix = std::array<A,3>;
using Layer = std::array<Matrix,7>;
using Norms = std::array<A,4>;
namespace {
struct Session {
    std::vector<A> tmp, cache;
    std::vector<std::optional<A>> predictions;
    std::vector<Layer> matrices;
    std::vector<Norms> norms;
    std::optional<Matrix> embedding, output;
    std::optional<A> final_norm, prompt;
    int layers=0, width=0, capacity=0, slots=0;

    int insert(A x) {
        if (tmp.size()>=64) throw std::length_error("temporary limit");
        tmp.emplace_back(std::move(x));
        return int(tmp.size()-1);
    }
    int retain(A x) {
        tmp.clear();
        return insert(std::move(x));
    }
    const A& get(int i) const { return tmp.at(i); }
    void clear_kv() {
        cache.clear();
        predictions.clear();
        predictions.resize(slots);
        for (int i=0; i<layers*2; ++i)
            cache.emplace_back(mx::zeros({1,8,capacity,128},mx::bfloat16));
    }
};
Session& state() {
    static Session session;
    return session;
}

// No C++ exception may unwind through a Fortran call frame.
template<class Callback>
int checked(Callback fn) noexcept {
    try { return fn(); }
    catch (const std::exception& error) {
        std::fprintf(stderr,"MLX operator failed (%s)\n",error.what());
    } catch (...) {
        std::fputs("MLX operator failed\n", stderr);
    }
    return -1;
}
A linear(const A& x,const Matrix& w) {
    return mx::quantized_matmul(x,w[0],w[1],w[2],true,64,4);
}
A silu(const A& x) {
    static auto compiled=mx::compile([](const std::vector<A>& args){
        return std::vector<A>{args[0]*mx::sigmoid(args[0])};
    },true);
    return compiled({x})[0];
}
} // namespace

extern "C" int fpp_mx_open(const char* file,const int* prompt,int n,int slots) {
    return checked([&]{
        auto& s=state();
        if (s.layers || n<1 || n>4096 || slots<1 || slots>4096) return -1;
        auto data=mx::load_safetensors(file).first;
        auto weights=[&](const std::string& prefix) {
            return Matrix{data.at(prefix+".weight"),data.at(prefix+".scales"),data.at(prefix+".biases")};
        };
        std::vector<A> all;
        for (auto& [key,value] : data) all.push_back(value);
        mx::eval(all);
        s.layers=data.count("lm_head.weight") ? 36 : 28;
        s.width=int(data.at("model.norm.weight").size());
        s.embedding=weights("model.embed_tokens");
        s.output=s.layers==36 ? weights("lm_head") : *s.embedding;
        s.final_norm=data.at("model.norm.weight");
        for (int i=0;i<s.layers;++i) {
            const auto p="model.layers."+std::to_string(i)+".";
            s.matrices.push_back(Layer{
                weights(p+"self_attn.q_proj"),weights(p+"self_attn.k_proj"),
                weights(p+"self_attn.v_proj"),weights(p+"self_attn.o_proj"),
                weights(p+"mlp.gate_proj"),weights(p+"mlp.up_proj"),weights(p+"mlp.down_proj")});
            s.norms.push_back(Norms{
                data.at(p+"input_layernorm.weight"),data.at(p+"post_attention_layernorm.weight"),
                data.at(p+"self_attn.q_norm.weight"),data.at(p+"self_attn.k_norm.weight")});
        }
        s.tmp.reserve(64);
        s.prompt=A(prompt,mx::Shape{n},mx::int32);
        mx::eval(*s.prompt);
        s.slots=slots;
        s.capacity=(n+slots+255)/256*256;
        s.clear_kv();
        return s.layers;
    });
}

extern "C" int fpp_mx_embed(int source,int pos,int count) {
    return checked([&]{
        auto& s=state();
        if (count<1 || pos<0 || count>s.capacity-pos || source< -2) return -1;
        auto ids=source==-2 ? mx::zeros({count},mx::int32)
                           : source==-1 ? mx::slice(*s.prompt,{pos},{pos+count})
                                        : s.predictions.at(source).value();
        if (ids.size()!=size_t(count)) return -1;
        auto& table=s.embedding.value();
        auto rows=[&](int k){return mx::take(table[k],ids,0);};
        auto h=mx::dequantize(rows(0),rows(1),rows(2),64,4);
        return s.retain(mx::reshape(h,{1,count,s.width}));
    });
}

extern "C" int fpp_mx_linear(int x,int i,int p) {
    return checked([&]{
        auto& s=state();
        return s.insert(linear(s.get(x),i<0?s.output.value():s.matrices.at(i).at(p)));
    });
}

extern "C" int fpp_mx_norm(int x,int i,int p) {
    return checked([&]{
        auto& s=state();
        const auto& norm=i<0?s.final_norm.value():s.norms.at(i).at(p);
        return s.insert(mx::fast::rms_norm(s.get(x),norm,1e-6f));
    });
}

extern "C" int fpp_mx_heads(int x,int heads) {
    return checked([&]{
        auto& s=state();
        return s.insert(mx::reshape(s.get(x),{1,-1,heads,128}));
    });
}

extern "C" int fpp_mx_layout(int x) {
    return checked([&]{
        auto& s=state();
        return s.insert(mx::transpose(s.get(x),{0,2,1,3}));
    });
}

extern "C" int fpp_mx_rope(int x,int pos) {
    return checked([&]{
        auto& s=state();
        return s.insert(mx::fast::rope(s.get(x),128,false,1000000.f,1.f,pos));
    });
}

extern "C" int fpp_mx_store(int x,int index,int pos) {
    return checked([&]{
        auto& s=state();
        auto& target=s.cache.at(index);
        int end=pos+s.get(x).shape(2);
        if (pos<0 || end>s.capacity) return -1;
        target=mx::slice_update(target,s.get(x),{0,0,pos,0},{1,8,end,128});
        return s.insert(mx::slice(target,{0,0,0,0},{1,8,end,128}));
    });
}

extern "C" int fpp_mx_attention(int q,int k,int v) {
    return checked([&]{
        auto& s=state();
        auto &queries=s.get(q);
        auto y=mx::fast::scaled_dot_product_attention(queries,s.get(k),s.get(v),
                    1.0f/std::sqrt(128.0f),queries.shape(2)==1?"":"causal");
        return s.insert(mx::reshape(mx::transpose(y,{0,2,1,3}),{1,queries.shape(2),-1}));
    });
}

extern "C" int fpp_mx_add(int x,int y) {
    return checked([&]{auto& s=state();return s.insert(s.get(x)+s.get(y));});
}

extern "C" int fpp_mx_gate(int x,int y) {
    return checked([&]{auto& s=state();return s.insert(silu(s.get(x))*s.get(y));});
}

extern "C" int fpp_mx_retain(int x) {
    return checked([&]{auto& s=state();return s.retain(s.get(x));});
}

extern "C" int fpp_mx_commit() {
    return checked([&]{
        auto& s=state();
        s.tmp.clear();
        mx::eval(s.cache);
        return 0;
    });
}

extern "C" int fpp_mx_predict(int x,int slot) {
    return checked([&]{
        auto& s=state();
        const auto& logits=s.get(x);
        if (logits.size()!=151936 || logits.dtype()!=mx::bfloat16) return -1;
        auto row=mx::reshape(logits,{1,-1});
        auto scores=row-mx::logsumexp(row,true);
        auto word=mx::argmax(scores,-1);
        s.predictions.at(slot)=word;
        s.tmp.clear();
        mx::async_eval(word);
        return slot;
    });
}

extern "C" int fpp_mx_take(int slot) {
    return checked([&]{
        auto& value=state().predictions.at(slot).value();
        return int(value.item<unsigned int>());
    });
}

extern "C" int fpp_mx_sync(int reset) {
    return checked([&]{
        mx::synchronize();
        if (reset) state().clear_kv();
        return 0;
    });
}
