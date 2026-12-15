#pragma once
#include "../phase335_344/Delta.hpp"
namespace iae345 {
using namespace iae335;

// Half-open pixel coordinates. Empty rectangles describe no change.
struct Rect {
    int l=0,t=0,r=0,b=0;
    int width() const {return r-l;}
    int height() const {return b-t;}
    bool empty() const {return r<=l||b<=t;}
    size_t area() const {return empty()?0:size_t(width())*height();}
};
inline Rect unite(Rect a,Rect b){
    if(a.empty()) return b;
    if(b.empty()) return a;
    return {std::min(a.l,b.l),std::min(a.t,b.t),std::max(a.r,b.r),std::max(a.b,b.b)};
}
struct Bounds {
    int x0=0,y0=0,x1=0,y1=0;
    void scan(const FrozenMap& field){
        int w=field.width(),h=field.height();
        for(int y=0;y<h;++y) for(int x=0;x<w;++x){
            auto p=field.data()[y*w+x];
            int a=int(std::clamp(x+p.x,0.f,float(w-1)));
            int b=int(std::clamp(y+p.y,0.f,float(h-1)));
            x0=std::min(x0,a-x);
            x1=std::max(x1,std::min(w-1,a+1)-x);
            y0=std::min(y0,b-y);
            y1=std::max(y1,std::min(h-1,b+1)-y);
        }
    }
};
struct PatchUpdate {
    Update result;
    Rect write,work;
    bool local=false;
};
class PatchStream {
    friend class iae355::Adaptive;
    const int w,h;
    const size_t budget;
    const std::string code;
    std::shared_ptr<const FrozenMap> field;
    Delta delta;
    Bounds displacement;
    Rect expand(Rect a,char op,bool inverse) const {
        if(a.empty()) return {};
        Bounds d;
        if(op=='W') d=displacement;
        else if(op=='B'||op=='G'||op=='U') d={-4,-4,4,4};
        if(inverse) d={-d.x1,-d.y1,-d.x0,-d.y0};
        return {std::max(0,a.l+d.x0),std::max(0,a.t+d.y0),
                std::min(w,a.r+d.x1),std::min(h,a.b+d.y1)};
    }
    template<int S>
    static void filter(Pixel* cur,Pixel* tmp,int width,int height){
        for(int y=0;y<height;++y) horizontal<S>(cur+y*width,tmp+y*width,width);
        for(int y=0;y<height;++y){
            const Pixel* taps[9];
            for(int k=0;k<9;++k) taps[k]=tmp+edge(y+k-4,height)*width;
            // The center is read only at the current pixel, before its write.
            vertical<S>(taps,cur+y*width,cur+y*width,width);
        }
    }
    void warp(Rect work,const Pixel* cur,Pixel* tmp) const {
        for(int y=work.t;y<work.b;++y) for(int x=work.l;x<work.r;++x){
            auto d=field->data()[y*w+x];
            // Keep FP32 addition in global coordinates. Crop only the indices
            // of surplus halo samples that cannot reach the requested output.
            float u=std::clamp(x+d.x,0.f,float(w-1));
            float v=std::clamp(y+d.y,0.f,float(h-1));
            int a=int(u),b=int(v);
            auto at=[&](int xx,int yy){
                return cur[edge(yy-work.t,work.height())*work.width()+edge(xx-work.l,work.width())];
            };
            tmp[(y-work.t)*work.width()+x-work.l]=
                mix(mix(at(a,b),at(a+1,b),u-a),mix(at(a,b+1),at(a+1,b+1),u-a),v-b);
        }
    }
    void compute(Job job,Rect work,Rect write) const {
        Buffer storage(2*work.area());
        Pixel* cur=storage.data();
        Pixel* tmp=cur+work.area();
        int width=work.width(),height=work.height();
        for(int y=0;y<height;++y)
            std::copy_n(job.src+(y+work.t)*w+work.l,width,cur+y*width);
        for(char op:code){
            switch(op){
            case 'C':
                for(size_t i=0;i<work.area();++i) cur[i]=job.grade(cur[i]);
                break;
            case 'M':
                for(int y=0;y<height;++y) for(int x=0;x<width;++x)
                    for(auto& v:cur[y*width+x].c) v*=job.mask[(y+work.t)*w+x+work.l];
                break;
            case 'B': filter<0>(cur,tmp,width,height); break;
            case 'G': filter<1>(cur,tmp,width,height); break;
            case 'U': filter<2>(cur,tmp,width,height); break;
            case 'W': warp(work,cur,tmp);std::swap(cur,tmp);break;
            default:throw std::logic_error("opcode");
            }
        }
        for(int y=write.t;y<write.b;++y)
            std::copy_n(cur+(y-work.t)*width+write.l-work.l,write.width(),job.dst+y*w+write.l);
    }
public:
    PatchStream(std::string_view text,int width,int height,size_t cap,int threads,
                std::shared_ptr<const FrozenMap> map={}):
        w(width),h(height),budget(cap),code(text),field(std::move(map)),
        delta(code,w,h,cap,threads){
        if((code.find('W')!=code.npos)!=bool(field) ||
           (field && (field->width()!=w || field->height()!=h)))
            throw std::invalid_argument("static field");
        if(field) displacement.scan(*field);
    }
    void invalidate(){delta.invalidate();}
    size_t retainedBytes() const {return delta.retainedBytes();}
    PatchUpdate run(Job job,std::uint64_t from,std::uint64_t to,Rect source,Rect mask,
                    size_t maxWorkPixels){
        if(job.flow) throw std::invalid_argument("use fixed field only");
        Edit edit{from,to,{},{},{}};
        auto record=[&](Rect a,Changes& rows){
            if(a.l<0||a.t<0||a.r<a.l||a.b<a.t||a.r>w||a.b>h)
                throw std::invalid_argument("rect");
            if(!a.empty()) rows.push_back({a.t,a.b-1});
        };
        record(source,edit.source);record(mask,edit.mask);
        PatchUpdate status{};
        auto local=[&](Update& result){
            Rect write=source;
            for(char op:code){
                if(op=='M') write=unite(write,mask);
                write=expand(write,op,true);
            }
            if(write.empty()) return true;
            Rect work=write;
            for(auto it=code.rbegin();it!=code.rend();++it) work=expand(work,*it,false);
            const auto held=delta.retainedBytes();
            if(work.area()>maxWorkPixels || held>budget ||
               work.area()>(budget-held)/(2*sizeof(Pixel))) return false;
            compute(job,work,write);
            result.affected=result.rendered=write.height();
            status.local=true;status.write=write;status.work=work;
            return true;
        };
        status.result=delta.apply(job,edit,field,local);
        return status;
    }
};
}
