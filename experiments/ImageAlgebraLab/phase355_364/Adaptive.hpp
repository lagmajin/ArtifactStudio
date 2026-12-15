#pragma once
#include "../phase345_354/Patch.hpp"
namespace iae355 {
using namespace iae345;
struct Frame {
    Update update;
    size_t rectangles=0,workPixels=0,writePixels=0,extraBytes=0;
};
struct Notice {
    std::uint64_t base=0,next=0;
    std::vector<Rect> source,mask;
};
struct Pair { Rect write,work; };

class Adaptive {
    PatchStream p;
    int workers;
    Rect dependency(Rect write) const {
        for(auto it=p.code.rbegin();it!=p.code.rend();++it)
            write=p.expand(write,*it,false);
        return write;
    }
    void insert(std::vector<Pair>& boxes,Rect write) const {
        if(write.empty()) return;
        auto work=dependency(write);
        // Bounded greedy merge. Distant edits remain separate even if their
        // bounding rectangle covers the entire composition.
        for(size_t i=0;i<boxes.size();){
            auto joined=unite(write,boxes[i].write);
            auto area=dependency(joined);
            if(area.area()<=work.area()+boxes[i].work.area()){
                boxes[i]=boxes.back();
                boxes.pop_back();
                write=joined; work=area;
                i=0;
            }else ++i;
        }
        boxes.push_back({write,work});
    }
    static int unionHeight(const std::vector<Pair>& boxes,bool work){
        std::vector<Span> spans;
        for(auto& item:boxes){
            auto a=work?item.work:item.write;
            spans.push_back({a.t,a.b});
        }
        std::sort(spans.begin(),spans.end(),[](Span a,Span b){return a.first<b.first;});
        int end=0,count=0;
        for(auto s:spans){
            count+=std::max(0,s.last-std::max(end,s.first));
            end=std::max(end,s.last);
        }
        return count;
    }
public:
    Adaptive(std::string_view code,int w,int h,size_t budget,int threads,
             std::shared_ptr<const FrozenMap> map={}):
        p(code,w,h,budget,threads,std::move(map)),workers(std::min(threads,h)){}
    void invalidate(){p.invalidate();}
    size_t retainedBytes() const {return p.retainedBytes();}
    Frame run(Job job,const Notice& notice){
        if(job.flow) throw std::invalid_argument("dynamic map not supported");
        Edit edit{notice.base,notice.next,{},{},{}};
        auto validate=[&](const std::vector<Rect>& input,Changes& changes){
            for(Rect a:input){
                if(a.l<0||a.t<0||a.r<a.l||a.b<a.t||a.r>p.w||a.b>p.h)
                    throw std::invalid_argument("invalid notice");
                if(!a.empty()) changes.push_back({a.t,a.b-1});
            }
        };
        validate(notice.source,edit.source);validate(notice.mask,edit.mask);
        Frame f;
        auto local=[&](Update& result){
            if(notice.source.size()+notice.mask.size()>64) return false;
            std::vector<Pair> boxes;
            auto add=[&](Rect changed,bool mask){
                Rect write=mask?Rect{}:changed;
                for(char op:p.code){
                    if(op=='M'&&mask) write=unite(write,changed);
                    write=p.expand(write,op,true);
                }
                insert(boxes,write);
            };
            for(auto a:notice.source) add(a,false);
            for(auto a:notice.mask) add(a,true);
            if(boxes.empty()) return true;
            size_t work=0,peak=0;
            for(const auto& a:boxes){
                work+=a.work.area();
                peak=std::max(peak,a.work.area());
            }
            // A heuristic for the measured 8-worker CPU. It does not predict
            // scheduler delays or the actual number of active glow pixels.
            size_t rows=size_t(unionHeight(boxes,true))*p.w;
            size_t cutoff=std::min(size_t(p.w)*p.h/5,rows*5/(4*workers));
            size_t held=retainedBytes();
            if(work>cutoff || held>p.budget || peak>(p.budget-held)/(2*sizeof(Pixel)))
                return false;
            f.rectangles=boxes.size();
            f.workPixels=work;
            f.extraBytes=peak*2*sizeof(Pixel);
            for(auto a:boxes){
                p.compute(job,a.work,a.write);
                f.writePixels+=a.write.area();
            }
            result.affected=result.rendered=unionHeight(boxes,false);
            return true;
        };
        f.update=p.delta.apply(job,edit,p.field,local);
        if(!f.rectangles) f.writePixels=size_t(f.update.rendered)*p.w;
        return f;
    }
};
}
