#pragma once
#include "../phase325_334/Prepared.hpp"
#include <cstring>
#include <cstdint>
#include <memory>

namespace iae345 { class PatchStream; }
namespace iae355 { class Adaptive; }
namespace iae335 {
using namespace iae305;
using Changes=std::vector<Span>; // inclusive rows
struct Edit {
    std::uint64_t base=0,next=0;
    Changes source,mask,flow;
};
using Bits=std::vector<unsigned char>;

inline Bits marked(const Changes& ranges,int h){
    Bits bits(h);
    for(auto r:ranges){
        if(r.first<0||r.last>=h||r.first>r.last) throw std::invalid_argument("edit range");
        std::fill(bits.begin()+r.first,bits.begin()+r.last+1,1);
    }
    return bits;
}

// Forward through the chain. Every W and M consumes the same map and mask.
inline Bits propagate(std::string_view code,int h,const Edit& edit,const History& history){
    auto dirty=marked(edit.source,h);
    auto mask=marked(edit.mask,h);
    auto flow=marked(edit.flow,h);
    std::vector<int> prefix(h+1);
    for(char op:code){
        if(op=='C') continue;
        if(op=='M'){
            for(int y=0;y<h;++y) dirty[y]|=mask[y];
            continue;
        }
        for(int y=0;y<h;++y) prefix[y+1]=prefix[y]+dirty[y];
        if(op=='W' && history.need.size()!=size_t(h)) throw std::invalid_argument("history");
        for(int y=0;y<h;++y){
            auto range=op=='W' ? history.need[y] : Span{std::max(0,y-4),std::min(h-1,y+4)};
            dirty[y]=prefix[range.last+1]!=prefix[range.first] || (op=='W'&&flow[y]);
        }
    }
    return dirty;
}

// Minimum longest contiguous output span covering every set bit with at
// most n workers. Greedy feasibility test, then shrink trailing clean rows.
inline Changes cover(const Bits& bits,int n){
    if(n<1) throw std::invalid_argument("workers");
    std::vector<int> points;
    for(int i=0;i<int(bits.size());++i) if(bits[i]) points.push_back(i);
    if(points.empty()) return {};
    int low=1,high=points.back()-points.front()+1;
    auto count=[&](int length){
        int end=-1,used=0;
        for(int y:points) if(y>end){
            end=y+length-1;
            ++used;
        }
        return used;
    };
    while(low<high){
        int mid=(low+high)/2;
        if(count(mid)<=n) high=mid;
        else low=mid+1;
    }
    Changes out;
    for(int y:points){
        if(out.empty()||y-out.back().first>=low) out.push_back({y,y});
        else out.back().last=y;
    }
    return out;
}

struct Update {
    BandResults bands;
    int affected=0,rendered=0;
    bool reset=false;
};

// Caller preserves the last successful destination and reports all changed
// source/mask/flow rows, including both old and new locations. Call invalidate
// on external destination writes, allocation replacement or missing history.
class Delta {
    std::string code;
    int h;
    ReusableAccess executor;
    bool valid=false;
    std::uint64_t revision=0;
    Job last{};
    std::shared_ptr<const FrozenMap> snapshot;
public:
    Delta(std::string_view text,int width,int height,size_t budget,int workers):
        code(text),h(height),executor(text,width,height,budget,workers){}
    void invalidate(){valid=false;snapshot.reset();}
    size_t retainedBytes() const {return executor.retainedBytes();}
    Update run(Job job,const Edit& edit,std::shared_ptr<const FrozenMap> map={}){
        return apply(job,edit,std::move(map),[](Update&){return false;});
    }
private:
    friend class iae345::PatchStream;
    friend class iae355::Adaptive;
    template<class Local>
    Update apply(Job job,const Edit& edit,std::shared_ptr<const FrozenMap> map,Local local){
        if(edit.next<=edit.base) throw std::invalid_argument("non-increasing revision");
        bool reset=!valid || revision!=edit.base || job.dst!=last.dst || job.src!=last.src ||
            job.mask!=last.mask || job.flow!=last.flow || map!=snapshot ||
            (code.find('C')!=code.npos && std::memcmp(job.grade.m,last.grade.m,sizeof(job.grade.m)));
        valid=false;
        Update result{};
        result.reset=reset;
        if(reset || ((!edit.source.empty() || !edit.mask.empty() || !edit.flow.empty()) && !local(result))){
            auto select=[&](const History& history,int n,int height){
                Bits dirty=propagate(code,height,edit,history);
                if(reset) std::fill(dirty.begin(),dirty.end(),1);
                result.affected=int(std::count(dirty.begin(),dirty.end(),1));
                auto ranges=cover(dirty,n);
                for(auto r:ranges) result.rendered+=r.last-r.first+1;
                return ranges;
            };
            result.bands=executor.selected(job,map.get(),select);
        }
        last=job;
        snapshot=std::move(map);
        revision=edit.next;
        valid=true;
        return result;
    }
};
}
