#pragma once
#include "../phase275_284/Planner.hpp"

namespace iae305 {
using namespace iae275;

// The first output line may jump far down. Counting displacement magnitude
// alone would overallocate when both endpoints move together.
struct Span {int first,last;};
struct History {
    std::vector<Span> need;
    int retain=1;
    void scan(const Offset* flow,int w,int h){
        if(!flow) throw std::invalid_argument("missing inverse map");
        need.resize(h);
        retain=1;
        int frontier=-1;
        for(int y=0;y<h;++y){
            int low=h,high=-1;
            for(int x=0;x<w;++x){
                const auto p=flow[y*w+x];
                if(!std::isfinite(p.x)||!std::isfinite(p.y)) throw std::invalid_argument("invalid inverse map");
                const int v=int(std::clamp(y+p.y,0.f,float(h-1)));
                low=std::min(low,v);
                high=std::max(high,std::min(v+1,h-1));
            }
            need[y]={low,high};
            frontier=std::max(frontier,high);
            retain=std::max(retain,frontier-low+1);
        }
    }
};

struct BandAccess;
struct ReusableAccess;
class Rows {
    friend struct BandAccess;
    friend struct ReusableAccess;
    const int* slotOffsets=nullptr; // optional immutable row table, indexed by clamped y
    struct Stage {
        char op;
        int lines=0;
        int produced=0,filtered=0;
        size_t output=0,horizontal=0;
        std::array<bool,9> active{};
    };
    int w,h;
    size_t cap;
    std::string code;
    std::vector<Stage> stages;
    History history;
    const Span* externalNeed=nullptr; // team-owned only during a band run
    Buffer workspace;
    size_t zeroOffset=0;
    bool skipDark;
    Job job{};
    static bool filter(char op){return op=='B'||op=='G'||op=='U';}
    int historyFor(char consumer) const {
        if(consumer=='W') return history.retain;
        if(consumer=='G'||consumer=='U') return std::min(h,5);
        return 1;
    }
    size_t layout(){
        size_t count=0;
        auto allocate=[&](int n){
            size_t start=count;
            size_t pixels=size_t(n)*w;
            if(pixels>cap/sizeof(Pixel)-count) throw std::length_error("row budget");
            count+=pixels;
            return start;
        };
        for(size_t i=0;i<stages.size();++i){
            Stage& s=stages[i];
            s.produced=0;s.filtered=0;
            s.lines=i+1==stages.size()?0:historyFor(stages[i+1].op);
            s.output=allocate(s.lines);
            if(filter(s.op)) s.horizontal=allocate(std::min(9,h));
        }
        if(skipDark && code.find('G')!=code.npos) zeroOffset=allocate(1);
        return count;
    }
    Pixel* output(Stage& s,int y){
        if(!s.lines) return job.dst+size_t(y)*w;
        return workspace.data()+s.output+(y%s.lines)*w;
    }
    const Pixel* previous(int i,int y){
        if(i==0) return job.src+size_t(y)*w;
        Stage& parent=stages[i-1];
        if(y>=parent.produced||y<parent.produced-parent.lines)
            throw std::logic_error("stale row");
        return output(parent,y);
    }
    Pixel* filtered(Stage& s,int y){
        return workspace.data()+s.horizontal+(y%9)*w;
    }
    void ensure(int i,int last){
        if(i<0) return;
        Stage& s=stages[i];
        while(s.produced<=last){
            int y=s.produced;
            Pixel* out=output(s,y);
            switch(s.op){
            case 'B': convolution<0>(i,y,out); break;
            case 'G': convolution<1>(i,y,out); break;
            case 'U': convolution<2>(i,y,out); break;
            case 'W': warp(i,y,out); break;
            case 'C': case 'M': case 'P': {
                ensure(i-1,y);
                auto* in=previous(i,y);
                if(s.op=='C'){
                    for(int x=0;x<w;++x) out[x]=job.grade(in[x]);
                }else if(s.op=='M'){
                    for(int x=0;x<w;++x){
                        Pixel p=in[x];
                        for(float& v:p.c) v*=job.mask[y*w+x];
                        out[x]=p;
                    }
                }else{
                    Job local=job;
                    local.src=in;local.mask=job.mask+y*w;
                    local.prepare(0,w,out);
                }
                break;
            }
            default: throw std::logic_error("unknown opcode");
            }
            ++s.produced;
        }
    }
    template<int S>
    void convolution(int i,int y,Pixel* out){
        Stage& s=stages[i];
        while(s.filtered<=std::min(h-1,y+4)){
            int t=s.filtered++;
            ensure(i-1,t);
            auto* p=previous(i,t);
            if constexpr(S==1){
                if(skipDark){
                    bool bright=false;
                    for(int x=0;x<w;++x){
                        const auto* c=p[x].c;
                        if(c[0]>1 || c[1]>1 || c[2]>1){bright=true;break;}
                    }
                    s.active[t%9]=bright;
                    if(!bright) continue;
                }
            }
            horizontal<S>(p,filtered(s,t),w);
        }
        const Pixel* taps[9];
        bool any=false;
        for(int k=0;k<9;++k){
            int t=edge(y+k-4,h);
            if constexpr(S==1){
                if(skipDark&&!s.active[t%9]){
                    taps[k]=workspace.data()+zeroOffset;
                    continue;
                }
                any=true;
            }
            taps[k]=filtered(s,t);
        }
        const Pixel* center=S==0?nullptr:previous(i,y);
        if constexpr(S==1){
            if(!any){
                for(int x=0;x<w;++x){
                    Pixel p=center[x];
                    for(int c=0;c<3;++c) p.c[c]+=0.f;
                    out[x]=p;
                }
                return;
            }
        }
        vertical<S>(taps,center,out,w);
    }
    void warp(int i,int y,Pixel* out){
        const auto span=externalNeed?externalNeed[y]:history.need[y];
        ensure(i-1,span.last);
        if(i) (void)previous(i,span.first);
        const Pixel* image=i ? workspace.data()+stages[i-1].output : job.src;
        int lines=i ? stages[i-1].lines : h;
        for(int x=0;x<w;++x){
            const auto d=job.flow[y*w+x];
            float u=std::clamp(x+d.x,0.f,float(w-1));
            float v=std::clamp(y+d.y,0.f,float(h-1));
            int a=int(u),b=std::min(a+1,w-1),r=int(v);
            const Pixel* lo;
            const Pixel* hi;
            if(slotOffsets && i){
                lo=image+slotOffsets[r];
                hi=image+slotOffsets[r+1];
            }else{
                lo=image+(r%lines)*w;
                hi=image+(std::min(r+1,h-1)%lines)*w;
            }
            out[x]=mix(mix(lo[a],lo[b],u-a),mix(hi[a],hi[b],u-a),v-r);
        }
    }
    void allocatePixels(size_t need){
        if(need>workspace.size()){
            // Release before growth so old and new pixel allocations never overlap.
            Buffer{}.swap(workspace);
            workspace.resize(need);
        }
        if(skipDark && code.find('G')!=code.npos)
            std::fill_n(workspace.data()+zeroOffset,w,Pixel{});
    }
public:
    Rows(std::string_view text,int width,int height,size_t budget,bool skip=true)
        :w(dimension(width)),h(dimension(height)),cap(budget),code(text),skipDark(skip){
        if(text.empty()||text.size()>256||text.find_first_not_of("CMBGUW")!=text.npos)
            throw std::invalid_argument("invalid chain");
        for(size_t i=0;i<text.size();++i){
            if(text.substr(i,2)=="CM"){stages.push_back({'P'});++i;}
            else stages.push_back({text[i]});
        }
    }
    size_t run(const Job& in){
        if(!in.src||!in.dst||in.src==in.dst||
           (!in.mask&&code.find('M')!=code.npos)) throw std::invalid_argument("buffers");
        job=in;
        if(code.find('W')!=code.npos) history.scan(in.flow,w,h);
        size_t need=layout();
        allocatePixels(need);
        ensure(int(stages.size())-1,h-1);
        return need*sizeof(Pixel);
    }
    size_t retainedBytes() const {return workspace.capacity()*sizeof(Pixel);}
    int warpRows() const {return history.retain;}
};
}
