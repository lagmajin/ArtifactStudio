#include "../phase225_234/Pipeline.hpp"
#include <coroutine>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <cmath>
#include <exception>
using namespace iae225;
#define CHECK(x) do {if(!(x)){std::fprintf(stderr,"failure line %d: %s\n",__LINE__,#x); std::abort();}}while(false)
using uint=unsigned;
using std::clamp;
struct uint3 {uint x,y;};
uint3 Size;
struct float3 {
    float x,y,z;
    float3(float v=0):x(v),y(v),z(v){}
    float3(float a,float b,float c):x(a),y(b),z(c){}
    void operator+=(float3 b){x+=b.x;y+=b.y;z+=b.z;}
};
float3 operator+(float3 a,float3 b){a+=b;return a;}
float3 operator-(float3 a,float3 b){return {a.x-b.x,a.y-b.y,a.z-b.z};}
float3 operator*(float a,float3 b){return {a*b.x,a*b.y,a*b.z};}
float3 operator/(float3 a,float b){return {a.x/b,a.y/b,a.z/b};}
float3 max(float3 a,float b){return {std::max(a.x,b),std::max(a.y,b),std::max(a.z,b)};}
bool operator>(float3 a,float b){return a.x>b||a.y>b||a.z>b;}
bool any(bool v){return v;}
struct float4 {float3 rgb;float a;};
struct int3 {int x,y,z;};
struct {
    const Pixel* src;
    float4 Load(int3 p){
        CHECK(uint(p.x)<Size.x && uint(p.y)<Size.y);
        auto c=src[p.y*Size.x+p.x].c;
        return {{c[0],c[1],c[2]},c[3]};
    }
} Background;
Buffer got;
std::vector<int> writes;
void store(uint3 p,float3 rgb,float a){
    CHECK(p.x<Size.x && p.y<Size.y);
    auto i=p.y*Size.x+p.x;
    CHECK(++writes[i]==1);
    got[i]={{rgb.x,rgb.y,rgb.z,a}};
}
struct Task {
    struct promise_type {
        int line=0;
        Task get_return_object(){return {std::coroutine_handle<promise_type>::from_promise(*this)};}
        std::suspend_always initial_suspend(){return {};}
        std::suspend_always final_suspend() noexcept{return {};}
        std::suspend_always yield_value(int l){line=l;return {};}
        void return_void(){}
        void unhandled_exception(){std::terminate();}
    };
    std::coroutine_handle<promise_type> h;
};
int epoch=0,group=0;
// All shared RGB accesses in this shader are either read-only or single-write
// per slot per barrier interval. Reject both stale input and mixed accesses.
template<int N> struct Shared {
    struct Slot {
        float3 v;
        int written=0,read=0,owner=0;
        void operator=(float3 p){
            CHECK(written!=epoch && read!=epoch);
            written=epoch; owner=group; v=p;
        }
        operator float3(){
            CHECK(owner==group && written!=epoch);
            read=epoch; return v;
        }
    } slots[N];
    Slot& operator[](int i){CHECK(i>=0 && i<N);return slots[i];}
};
unsigned long long horizontalTaps=0,verticalTaps=0;
#ifndef SUPPORT
#define SUPPORT 0
#endif
#include "body.inc"

int barriers[10]{};
void dispatch(uint x,uint y){
    auto h0=horizontalTaps,v0=verticalTaps;
    ++group;
    std::array<Task,256> tasks{};
    for(uint l=0;l<256;++l)
        tasks[l]=PairCS({x,y},l,{x*16+l%16,y*16+l/16});
    for(int round=0;;++round){
        ++epoch;
        int line=-1;
        for(uint i=0;i<256;++i){
            auto h=tasks[(i*73+group+round)%256].h;
            h.resume();
            int next=h.done()?0:h.promise().line;
            if(line<0) line=next;
            CHECK(line==next);
        }
        if(!line){
            CHECK(round<10);
            int expected=SPLIT?4:(LAYOUT==2?5:(LAYOUT==1?6:7));
#if SKIP
            expected=activeTile ? expected+1 : (SPLIT || LAYOUT ? 3 : 4);
#endif
            CHECK(round==expected);
            ++barriers[round];
            break;
        }
    }
    CHECK(horizontalTaps-h0<=768*9 && verticalTaps-v0<=576*9);
#if SKIP
    if(!activeTile) CHECK(horizontalTaps==h0 && verticalTaps==v0);
#endif
    for(auto& t:tasks)t.h.destroy();
}
int main(){
    std::mt19937 rng(235);
    bool used[1024]{};
    for(int k=0;k<384;++k){
        int index=borderIndex(k);
        CHECK(index>=0 && index<1024 && !used[index]);
        CHECK(index/32<4 || index/32>=28 || index%32<4 || index%32>=28);
        used[index]=true;
    }
    unsigned long long counts[24]{};
    int images=0;
    for(uint w:{1u,7u,15u,16u,17u,31u,32u,33u,35u,65u}) for(uint h:{1u,9u,15u,16u,17u,19u,34u}){
        Size={w,h};
        Buffer src(w*h),g(w*h),want(w*h);
        Reference ref(w,h);
        Background.src=src.data();
        got.resize(w*h);
        for(int m=0;m<24;++m){
            auto before=horizontalTaps+verticalTaps;
            for(uint i=0;i<w*h;++i){
                float t=float(rng()%4096)/4096;
                auto& p=src[i];
                p={{t,.5f*t,-.25f,t}};
                if(m==1) p={{8*t,2*t,4*t,t}};
                if(m==2 && i==w*h-1) p={{128,0,0,0}};
                if(m==3 && i%w==std::min(w-1,16u)) p={{2,3,4,1}};
                if(m==4) p={{1,std::nextafter(1.f,2.f),std::nextafter(1.f,0.f),.25f}};
                if(m==5) p={{0,0,0,-0.f}};
                if(m>=7 && m<=10 && i%w==std::min(w-1,16u+(m==7?3u:m==8?4u:m==9?7u:8u)))
                    p={{128,0,0,0}};
                if((m==11 && i/w==h/2) || (m==12 && i/w==i%w) ||
                   (m==13 && i%257==0) || (m==14 && (i==w-1 || i==(h-1)*w)) ||
                   (m==15 && i==(w*h)/2) || (m>=16 && i==((m-16)*7u%h)*w+(m-16)*11u%w)) p={{0,0,16,.25f}};
                if(m==6 && i==0) p={{0,32,0,1}};
            }
            ref.stage<1>(src.data(),g.data());
            ref.stage<2>(g.data(),want.data());
            writes.assign(w*h,0);
            for(uint y=0;y<(h+15)/16;++y) for(uint x=0;x<(w+15)/16;++x) dispatch(x,y);
            for(uint i=0;i<w*h;++i){
                CHECK(writes[i]==1);
                CHECK(!std::memcmp(&got[i],&want[i],sizeof(Pixel)));
            }
            counts[m]+=horizontalTaps+verticalTaps-before;
            ++images;
        }
    }
    std::printf("layout=%d split=%d skip=%d images=%d groups=%d",LAYOUT,SPLIT,SKIP,images,group);
    for(int i=0;i<10;++i) if(barriers[i]) std::printf(" sync%d=%d",i,barriers[i]);
    std::printf(" support=%d H=%llu V=%llu cases",SUPPORT,horizontalTaps,verticalTaps);
    for(auto n:counts) std::printf(" %llu",n);
    std::puts("");
}
