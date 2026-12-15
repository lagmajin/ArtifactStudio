#include "StageBands.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

using U = std::uint32_t;
using Rects = std::vector<U>;
using Pixel = std::array<float,4>;
using Image = std::vector<Pixel>;
#define REQUIRE(x) do { if (!(x)) { std::fprintf(stderr,"line %d\n",__LINE__); std::abort(); } } while(false)

std::vector<int> audit(int w, int h, const Rects& r, int radius=12) {
    int nx=(w+15)/16, ny=(h+15)/16;
    std::vector<int> mask(nx*ny);
    auto area=tile_bands::visit(w,h,r.data(),unsigned(r.size()/4),radius,[&](tile_bands::Box b){
        REQUIRE(b.right<=unsigned(nx) && b.bottom<=unsigned(ny));
        for(U y=b.top;y<b.bottom;++y) for(U x=b.left;x<b.right;++x)
            REQUIRE(++mask[y*nx+x]==1);
    });
    unsigned expected=0;
    for(int y=0;y<ny;++y) for(int x=0;x<nx;++x){
        bool hit=false;
        for(size_t i=0;i<r.size();i+=4){
            if(x*16+15>=int(r[i])-radius && x*16<=int(r[i+2])+radius &&
               y*16+15>=int(r[i+1])-radius && y*16<=int(r[i+3])+radius){
                hit=true;
                break;
            }
        }
        REQUIRE(mask[y*nx+x]==int(hit));
        expected+=hit;
    }
    REQUIRE(area==expected);
    return mask;
}

// Deterministic radius-four filter; all channels use identical sampling.
void region(const Image& in, Image& out, int w, int h, int x0,int y0,int x1,int y1){
    for(int y=y0;y<y1;++y) for(int x=x0;x<x1;++x){
        Pixel sum{};
        for(int dy=-4;dy<=4;++dy) for(int dx=-4;dx<=4;++dx){
            auto& p=in[std::clamp(y+dy,0,h-1)*w+std::clamp(x+dx,0,w-1)];
            for(int c=0;c<4;++c) sum[c]+=p[c];
        }
        for(int c=0;c<4;++c) out[y*w+x][c]=sum[c]/81.f;
    }
}

void pass(const Image& in, Image& out, int w, int h, const std::vector<int>* mask=nullptr){
    for(int y=0;y<h;++y) for(int x=0;x<w;++x){
        if(mask && !(*mask)[y/16*((w+15)/16)+x/16]) continue;
        region(in,out,w,h,x,y,x+1,y+1);
    }
}

int main(){
    // Expanded x ranges [0,16] and [18,42] both touch tile 1.
    REQUIRE(audit(48,16,{4,0,4,0,30,0,30,0})==std::vector<int>({1,1,1}));
    std::mt19937 rng(219);
    for(int k=0;k<3000;++k){
        U w=1+rng()%513,h=1+rng()%289;
        Rects r;
        for(int j=0;j<k%65;++j){
            U x=rng()%w,y=rng()%h;
            r.insert(r.end(),{x,y,U(std::min<U>(w-1,x+rng()%41)),U(std::min<U>(h-1,y+rng()%41))});
        }
        for(int radius:{4,8,12}) audit(w,h,r,radius);
    }
    for(U w:{1920u,3840u,7680u}){
        U h=w*9/16;
        audit(w,h,{});
        audit(w,h,{0,0,w-1,h-1});
        Rects r;
        for(U j=0;j<64;++j) r.insert(r.end(),{j*100%w,0,j*100%w,h-1});
        for(int radius:{4,8,12}) audit(w,h,r,radius);
    }
    constexpr int w=113,h=67;
    Image ca(w*h),cb(w*h),input(w*h),a(w*h),b(w*h),ref(w*h),cached(w*h);
    Image stages[3]={Image(w*h),Image(w*h),Image(w*h)};
    unsigned long long oldPixels=0, pixels[3]{};
    Rects previous;
    int full=0,partial=0,idle=0;
    for(int t=0;t<96;++t){
        const U x=(t/2*7)%w,y=(t/2*5)%h;
        Rects current{x,y,std::min<U>(w-1,x+8),std::min<U>(h-1,y+6)};
        Rects dirty;
        if(t%24==0) dirty={0,0,w-1,h-1};
        else if(current!=previous){
            dirty=previous;
            dirty.insert(dirty.end(),current.begin(),current.end());
        }
        previous=current;
        std::fill(input.begin(),input.end(),Pixel{.1f,.2f,.3f,.5f});
        for(U j=y;j<=current[3];++j) for(U i=x;i<=current[2];++i)
            input[j*w+i]={4.f,.125f,.25f,.5f};
        auto mask=audit(w,h,dirty);
        int n=int(std::count(mask.begin(),mask.end(),1));
        if(!n) ++idle;
        else if(n>=.9*mask.size()) { ++full; std::fill(mask.begin(),mask.end(),1); }
        else ++partial;
        pass(input,a,w,h); pass(a,b,w,h); pass(b,ref,w,h);
        for(int y=0;y<h;++y) for(int x=0;x<w;++x)
            oldPixels+=3*mask[y/16*((w+15)/16)+x/16];
        const Image* reference[]={&a,&b,&ref};
        for(int i=0;i<3;++i){
            auto& src=i ? stages[i-1] : input;
            stage_bands::visit(w,h,dirty.data(),unsigned(dirty.size()/4),4*(i+1),.9,
                [&](U x,U y,U endX,U endY){
                    region(src,stages[i],w,h,x,y,endX,endY);
                    pixels[i]+=(endX-x)*(endY-y);
                });
            REQUIRE(!std::memcmp(reference[i]->data(),stages[i].data(),w*h*sizeof(Pixel)));
        }
        pass(input,ca,w,h,&mask);
        pass(ca,cb,w,h,&mask);
        pass(cb,cached,w,h,&mask);
        REQUIRE(!std::memcmp(a.data(),ca.data(),a.size()*sizeof(Pixel)));
        REQUIRE(!std::memcmp(b.data(),cb.data(),b.size()*sizeof(Pixel)));
        REQUIRE(!std::memcmp(ref.data(),cached.data(),ref.size()*sizeof(Pixel)));
    }
    REQUIRE(pixels[0]+pixels[1]+pixels[2]<oldPixels);
    std::printf("pixels %llu -> %llu + %llu + %llu\n",oldPixels,pixels[0],pixels[1],pixels[2]);
    REQUIRE(full && idle && partial);
    std::printf("3010 geometry cases; 96 frames full=%d partial=%d idle=%d\n",full,partial,idle);
}
