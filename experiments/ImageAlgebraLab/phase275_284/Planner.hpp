#pragma once
#include "../phase265_274/Fusion.hpp"
#include <string>
#include <string_view>
#include <limits>

namespace iae275 {
using namespace iae265;

// A plan is valid for one immutable job. The budget covers temporary pixels,
// excluding caller-owned buffers, allocator bookkeeping and plan metadata.
struct Plan {
    std::vector<std::string> steps;
    size_t peak=0;
    int passes=0;
};
inline size_t workspace(std::string_view s,int w,int h,int r){
    size_t row=size_t(w)*sizeof(Pixel);
    if(s=="BGU") return 38*row;
    if(s=="CMBW") return (10+std::min(h,2*r+2))*row;
    if(s=="CMB") return 10*row;
    if(s=="B"||s=="G"||s=="U") return h*row;
    return 0;
}
inline int cost(std::string_view s){
    return s=="B"||s=="G"||s=="U" ? 2 : 1;
}
struct Policy {
    bool specializeCM=false;
    bool denseGlow=false;
    bool splitWarp=false;
    bool splitGlow=false;
};
inline Plan compile(std::string_view code,int w,int h,int r,size_t budget,bool fuse=true,Policy policy={}){
    dimension(w); dimension(h);
    if(code.empty()||code.size()>256||code.find_first_not_of("CMBGUW")!=code.npos||
       r<0||r>h) throw std::invalid_argument("chain or bound");
    const int n=int(code.size()), inf=100000;
    struct State {int score,next; size_t peak;};
    std::vector<State> dp(n+1,{inf,-1,0});
    dp[n]={0,n,0};
    for(int i=n-1;i>=0;--i){
        auto offer=[&](int end){
            if(dp[end].score==inf) return;
            auto s=code.substr(i,end-i);
            size_t ping=(i==0 && end==n)?0:size_t(w)*h*sizeof(Pixel);
            size_t peak=std::max(dp[end].peak,ping+workspace(s,w,h,r));
            if((policy.splitWarp && s=="CMBW") || (policy.splitGlow && s=="BGU")) return;
            int score=cost(s)+dp[end].score;
            if(peak<=budget && (score<dp[i].score || (score==dp[i].score && peak<dp[i].peak)))
                dp[i]={score,end,peak};
        };
        offer(i+1);
        if(!fuse) continue;
        for(auto s:{"CMB","CMBW","BGU"}){
            int len=int(std::string_view(s).size());
            if(code.substr(i,len)==s) offer(i+len);
        }
        for(int j=i;j<n && (code[j]=='C'||code[j]=='M');++j)
            if(j>i) offer(j+1);
    }
    if(dp[0].score==inf) throw std::length_error("temporary image budget");
    Plan p{{},dp[0].peak,dp[0].score};
    for(int i=0;i<n;i=dp[i].next) p.steps.emplace_back(code.substr(i,dp[i].next-i));
    return p;
}

template<int S>
void filter(const Job& j,int w,int h){
    Buffer tmp(size_t(w)*h);
    for(int y=0;y<h;++y) horizontal<S>(j.src+y*w,tmp.data()+y*w,w);
    for(int y=0;y<h;++y){
        const Pixel* rows[9];
        for(int k=0;k<9;++k) rows[k]=tmp.data()+edge(y+k-4,h)*w;
        vertical<S>(rows,j.src+y*w,j.dst+y*w,w);
    }
}
inline void cmb(const Job& j,int w,int h){
    Buffer work(10*w);
    auto row=[&](int y){return work.data()+w*(1+y%9);};
    for(int t=0;t<h+4;++t){
        if(t<h){
            j.prepare(t,w,work.data());
            horizontal<0>(work.data(),row(t),w);
        }
        if(t<4) continue;
        const Pixel* rows[9];
        for(int k=0;k<9;++k) rows[k]=row(edge(t+k-8,h));
        vertical<0>(rows,nullptr,j.dst+(t-4)*w,w);
    }
}

inline Plan execute(std::string_view code,int w,int h,const Job& input,size_t budget,bool fuse=true,Policy policy={}){
    dimension(w); dimension(h);
    if(!input.src||!input.dst||input.src==input.dst||
       (code.find('M')!=code.npos && !input.mask)) throw std::invalid_argument("buffers");
    int r=0;
    if(code.find('W')!=code.npos){
        if(!input.flow) throw std::invalid_argument("flow");
        float maxY=0;
        for(int i=0;i<w*h;++i){
            auto d=input.flow[i];
            if(!std::isfinite(d.x)||!std::isfinite(d.y)) throw std::invalid_argument("flow");
            maxY=std::max(maxY,std::abs(d.y));
        }
        r=int(std::ceil(std::min(maxY,float(h))));
    }
    auto plan=compile(code,w,h,r,budget,fuse,policy);
    Buffer ping(plan.steps.size()>1 ? size_t(w)*h : 0);
    Job j=input;
    size_t left=plan.steps.size();
    for(const auto& s:plan.steps){
        j.dst=(left--%2)?input.dst:ping.data();
        if(s=="CMBW") Streamed(w,h,r).run(j);
        else if(s=="CMB") cmb(j,w,h);
        else if(s=="BGU"){
            if(policy.denseGlow) Stream(w,h).run<false>(j.src,j.dst);
            else Stream(w,h).run<true>(j.src,j.dst);
        }
        else if(s=="CM" && policy.specializeCM){
            for(int y=0;y<h;++y) j.prepare(y,w,j.dst+y*w);
        }
        else if(s=="B") filter<0>(j,w,h);
        else if(s=="G") filter<1>(j,w,h);
        else if(s=="U") filter<2>(j,w,h);
        else if(s=="W") for(int y=0;y<h;++y) j.warp(y,w,h,j.src,h);
        else for(int i=0;i<w*h;++i){
            Pixel p=j.src[i];
            for(char op:s){
                if(op=='C') p=j.grade(p);
                else for(float& v:p.c) v*=j.mask[i];
            }
            j.dst[i]=p;
        }
        j.src=j.dst;
    }
    return plan;
}
}
