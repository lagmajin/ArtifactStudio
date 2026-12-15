#pragma once
#include <algorithm>
#include <array>
#include <cstddef>
#include <vector>

namespace iae225 {
struct alignas(16) Pixel { float c[4]; };
static_assert(sizeof(Pixel)==16);
using Buffer=std::vector<Pixel>;
constexpr float weights[]={1,8,28,56,70,56,28,8,1};
inline int edge(int i,int n){return std::clamp(i,0,n-1);}

template<int Stage>
void horizontal(const Pixel* src,Pixel* dst,int w){
    for(int x=0;x<w;++x){
        Pixel sum{};
        for(int k=0;k<9;++k){
            const Pixel& p=src[edge(x+k-4,w)];
            for(int c=0;c<(Stage==0?4:3);++c){
                float v=p.c[c];
                if constexpr(Stage==1) v=std::max(v-1.f,0.f);
                sum.c[c]+=weights[k]*v;
            }
        }
        for(float& v:sum.c) v*=1.f/256;
        dst[x]=sum;
    }
}

template<int Stage>
void vertical(const Pixel* const* rows,const Pixel* center,Pixel* dst,int w){
    for(int x=0;x<w;++x){
        Pixel s{};
        for(int k=0;k<9;++k)
            for(int c=0;c<(Stage==0?4:3);++c)
                s.c[c]+=weights[k]*rows[k][x].c[c];
        for(float& v:s.c) v*=1.f/256;
        if constexpr(Stage!=0){
            const Pixel& p=center[x];
            for(int c=0;c<3;++c){
                if constexpr(Stage==1) s.c[c]=p.c[c]+.5f*s.c[c];
                else s.c[c]=p.c[c]+.75f*(p.c[c]-s.c[c]);
            }
            s.c[3]=p.c[3];
        }
        dst[x]=s;
    }
}

// Valid for positive dimensions, distinct buffers, finite intermediates.
// Reference uses one horizontal scratch and one intermediate, ping-ponging
// through the caller's output. No input mutation.
struct Reference {
    int w,h;
    Buffer scratch,tmp;
    Reference(int x,int y):w(x),h(y),scratch(size_t(x)*y),tmp(scratch.size()){}
    template<int S> void stage(const Pixel* src,Pixel* dst){
        for(int y=0;y<h;++y) horizontal<S>(src+y*w,scratch.data()+y*w,w);
        for(int y=0;y<h;++y){
            const Pixel* r[9];
            for(int k=0;k<9;++k) r[k]=scratch.data()+edge(y+k-4,h)*w;
            vertical<S>(r,src+y*w,dst+y*w,w);
        }
    }
    void run(const Pixel* src,Pixel* dst){
        stage<0>(src,dst);
        stage<1>(dst,tmp.data());
        stage<2>(tmp.data(),dst);
    }
};

struct Stream {
    int w,h;
    // 27 horizontal rows, two delayed center FIFOs of five rows each, one zero row.
    Buffer mem;
    std::array<bool,9> bright{};
    Stream(int x,int y):w(x),h(y),mem(38ull*x){}
    Pixel* row(int i){return mem.data()+i*w;}
    template<int S> Pixel* center(int y){
        static_assert(S==1 || S==2);
        return row(27+(S-1)*5+y%5);
    }
    template<int S,bool Skip>
    void tick(int t,const Pixel* src,Pixel* dst){
        if(t<h){
            const Pixel* p=src+t*w;
            if constexpr(S!=0) p=center<S>(t);
            bool active=true;
            if constexpr(S==1 && Skip){
                active=false;
                for(int x=0;x<w;++x){
                    const auto& c=p[x].c;
                    if(c[0]>1 || c[1]>1 || c[2]>1){active=true;break;}
                }
                bright[t%9]=active;
            }
            if(active) horizontal<S>(p,row(9*S+t%9),w);
        }
        if(t<4) return;
        int y=t-4;
        const Pixel* r[9];
        bool active=false;
        for(int k=0;k<9;++k){
            int slot=edge(y+k-4,h)%9;
            r[k]=row(9*S+slot);
            if constexpr(S==1 && Skip) active|=bright[slot];
        }
        Pixel* out=dst+y*w;
        if constexpr(S<2) out=center<S+1>(y);
        const Pixel* p=nullptr;
        if constexpr(S!=0) p=center<S>(y);
        if constexpr(S==1 && Skip){
            if(!active){
                // Match the reference's signed-zero behavior.
                for(int x=0;x<w;++x){
                    out[x]=p[x];
                    for(int c=0;c<3;++c) out[x].c[c]+=0.f;
                }
                return;
            }
            // Mixed windows must substitute zero for skipped horizontal rows.
            for(int k=0;k<9;++k)
                if(!bright[edge(y+k-4,h)%9]) r[k]=row(37);
        }
        vertical<S>(r,p,out,w);
    }
    template<bool Skip> void run(const Pixel* src,Pixel* dst){
        for(int t=0;t<h+12;++t){
            if(t<h+4) tick<0,Skip>(t,src,dst);
            if(t>=4 && t<h+8) tick<1,Skip>(t-4,src,dst);
            if(t>=8) tick<2,Skip>(t-8,src,dst);
        }
    }
};
}
