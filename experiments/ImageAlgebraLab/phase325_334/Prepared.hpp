#pragma once
#include "../phase315_324/Bands.hpp"

namespace iae305 {
struct WarpIndex {
    History history;
    std::vector<int> offsets;
    void scan(const Offset* field,int w,int h,int threads){
        if(!field) throw std::invalid_argument("missing flow");
        history.need.resize(h);
        int invalid=0;
#ifdef _OPENMP
#pragma omp parallel for schedule(static) num_threads(threads) reduction(|:invalid) if(threads>1)
#else
        (void)threads;
#endif
        for(int y=0;y<h;++y){
            int first=h,last=-1;
            for(int x=0;x<w;++x){
                auto p=field[y*w+x];
                if(!std::isfinite(p.x)||!std::isfinite(p.y)){
                    invalid=1;
                    continue;
                }
                int iy=int(std::clamp(y+p.y,0.f,float(h-1)));
                first=std::min(first,iy);
                last=std::max(last,std::min(iy+1,h-1));
            }
            history.need[y]={first,last};
        }
        if(invalid) throw std::invalid_argument("invalid flow");
        history.retain=1;
        int high=-1;
        for(const auto pair:history.need){
            high=std::max(pair.last,high);
            history.retain=std::max(history.retain,high-pair.first+1);
        }
        offsets.resize(h+1);
        for(int i=0;i<h;++i) offsets[i]=(i%history.retain)*w;
        offsets[h]=offsets[h-1];
    }
};

class FrozenMap {
    int w,h;
    std::vector<Offset> field;
    WarpIndex index;
    friend struct ReusableAccess;
public:
    FrozenMap(int x,int y,const std::vector<Offset>& flow,int threads=1):
        w(dimension(x)),h(dimension(y)){
        if(flow.size()!=size_t(w)*h||threads<1||threads>64)
            throw std::invalid_argument("snapshot shape");
        field=flow;
        index.scan(field.data(),w,h,threads);
    }
    FrozenMap(const FrozenMap&)=delete;
    FrozenMap& operator=(const FrozenMap&)=delete;
    int width() const {return w;}
    int height() const {return h;}
    const Offset* data() const {return field.data();}
    size_t dataBytes() const {return field.size()*sizeof(Offset);}
};

// Not reentrant. An instance owns retained scratch for one immutable chain.
// Frozen maps own their copy. Dynamic jobs are rescanned on every invocation.
struct ReusableAccess {
private:
    using Worker=BandAccess::Worker;
    int w,h,maxBands;
    size_t cap;
    bool mapped;
    WarpIndex current;
    std::vector<Worker> workers;
    struct Whole {
        std::vector<Span> operator()(const History&,int n,int height) const {
            std::vector<Span> bands;
            for(int i=0;i<n;++i) bands.push_back({height*i/n,height*(i+1)/n-1});
            return bands;
        }
    };
    template<class Select>
    BandResults dispatch(Job j,const FrozenMap* frozen,Select&& select){
        auto& first=workers.front().rows;
        if(!j.src||!j.dst||j.src==j.dst||
           (!j.mask&&first.code.find('M')!=std::string::npos))
            throw std::invalid_argument("buffers");
        const WarpIndex* index=&current;
        if(frozen){
            if(!mapped||j.flow||frozen->w!=w||frozen->h!=h)
                throw std::invalid_argument("ambiguous or mismatched map");
            index=&frozen->index;
            j.flow=frozen->field.data();
        }else if(mapped) current.scan(j.flow,w,h,maxBands);
        auto& shared=index->history;
        // Every band has the same ring lengths. Derive the limit before growth.
        first.history.retain=shared.retain;
        size_t each=first.layout();
        int n=each?int(std::min(size_t(maxBands),cap/sizeof(Pixel)/each)):maxBands;
        if(n<1) throw std::length_error("no band fits");
        auto ranges=select(shared,n,h);
        if(ranges.size()>size_t(n)) throw std::invalid_argument("too many ranges");
        int prev=-1;
        for(auto part:ranges){
            if(part.first<=prev||part.last>=h||part.first>part.last)
                throw std::invalid_argument("overlapping or invalid ranges");
            prev=part.last;
        }
        if(ranges.empty()) return {};
        // Release unused workers first, then all undersized allocations before
        // any replacement. If large old buffers would violate the cap, trim.
        size_t limit=cap/sizeof(Pixel);
        size_t excess=limit-each*size_t(n);
        for(int i=0;i<maxBands;++i){
            Buffer& b=workers[i].rows.workspace;
            if(i>=n||b.size()<each||b.size()-each>excess) Buffer{}.swap(b);
            else excess-=b.size()-each;
        }
        n=int(ranges.size());
        BandResults result{each*n*sizeof(Pixel),0,n};
        for(int i=0;i<n;++i){
            auto& item=workers[i];
            item.first=ranges[i].first;
            item.last=ranges[i].last+1;
            item.work=0;
            item.failure=nullptr;
            BandAccess::bind(item,shared,j);
            if(item.size!=each) throw std::logic_error("inconsistent bands");
            item.rows.slotOffsets=mapped?index->offsets.data():nullptr;
            result.stageRows+=item.work;
        }
        // Prepare all buffers before starting the first output write.
#ifdef _OPENMP
#pragma omp parallel for schedule(static,1) num_threads(n) if(n>1)
#endif
        for(int i=0;i<n;++i){
            try{workers[i].rows.allocatePixels(each);}
            catch(...){workers[i].failure=std::current_exception();}
        }
        for(int i=0;i<n;++i) if(workers[i].failure) std::rethrow_exception(workers[i].failure);
#ifdef _OPENMP
#pragma omp parallel for schedule(static,1) num_threads(n) if(n>1)
#endif
        for(int i=0;i<n;++i) BandAccess::run(workers[i]);
        for(int i=0;i<n;++i) if(workers[i].failure) std::rethrow_exception(workers[i].failure);
        return result;
    }
public:
    ReusableAccess(std::string_view code,int width,int height,size_t budget,int bands)
        :w(dimension(width)),h(dimension(height)),maxBands(std::min(h,bands)),cap(budget),
         mapped(code.find('W')!=code.npos){
        if(bands<1||bands>64) throw std::invalid_argument("bands");
        workers.reserve(maxBands);
        for(int k=0;k<maxBands;++k) workers.emplace_back(code,w,h,budget,0,h);
    }
    BandResults run(Job j){return dispatch(j,nullptr,Whole{});}
    BandResults run(Job j,const FrozenMap& frozen){return dispatch(j,&frozen,Whole{});}
    template<class Select>
    BandResults selected(Job j,const FrozenMap* frozen,Select&& select){
        return dispatch(j,frozen,select);
    }
    size_t retainedBytes() const {
        size_t sum=0;
        for(const auto& item:workers) sum+=item.rows.retainedBytes();
        return sum;
    }
};
}
