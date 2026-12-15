#pragma once
#include "Planner.hpp"
#include <random>
#include <cstring>
namespace iae275 {
constexpr size_t unlimited=std::numeric_limits<size_t>::max();
constexpr Grade grade{{{1.25f,-.125f,0,.25f},{.25f,.75f,0,-.125f},{0,.5f,.625f,.0625f}}};

struct Scene {
    int w,h;
    Buffer src,a,b;
    std::vector<float> mask;
    std::vector<Offset> flow;
    Scene(int x,int y):w(x),h(y),src(w*h),a(w*h),b(w*h),mask(w*h),flow(w*h){
        std::mt19937 gen(275);
        for(int i=0;i<w*h;++i){
            float alpha=float(gen()%17)/16;
            src[i]={{(i%41==0?16.f:.25f)*alpha,-.125f*alpha,float(gen()%16)/16*alpha,alpha}};
            mask[i]=i%3?float(gen()%17)/16:float(i%2);
            flow[i]={float(i%7)-3.25f,float(i%17-8)/2};
        }
    }
    Plan run(const std::string& code,bool fuse,size_t budget=unlimited){
        Job j{src.data(),mask.data(),flow.data(),fuse?b.data():a.data(),grade};
        return execute(code,w,h,j,budget,fuse);
    }
    void verify(){if(std::memcmp(a.data(),b.data(),a.size()*sizeof(Pixel))) throw std::runtime_error("pixel mismatch");}
};

}
