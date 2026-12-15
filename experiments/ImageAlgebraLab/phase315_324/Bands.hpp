#pragma once
#include "../phase305_314/Rows.hpp"
#include <exception>

namespace iae305 {
struct BandResults {
    size_t pixelsBytes=0;
    size_t stageRows=0; // point and filter output rows, excluding horizontal scratch
    int workers=0;
};

// Bands are half-open. All coordinates remain global, even for fractional flows.
// A team exists only for the duration of renderBands.
struct BandAccess {
    struct Worker {
        Rows rows;
        int first,last;
        size_t size=0;
        size_t work=0;
        std::exception_ptr failure;
        Worker(std::string_view code,int w,int h,size_t cap,int begin,int end):
            rows(code,w,h,cap),first(begin),last(end){}
    };
    static void bind(Worker& worker, const History& shared,const Job& job){
        auto& r=worker.rows;
        r.job=job;
        r.externalNeed=shared.need.data();
        r.history.retain=shared.retain;
        worker.size=r.layout();
        int begin=worker.first,end=worker.last;
        for(int i=int(r.stages.size())-1;i>=0;--i){
            auto& s=r.stages[i];
            s.produced=begin;
            worker.work+=size_t(end-begin);
            if(r.filter(s.op)){
                begin=std::max(0,begin-4);
                end=std::min(r.h,end+4);
                s.filtered=begin;
            }else if(s.op=='W'&&i>0){
                int low=r.h,high=-1;
                for(int y=begin;y<end;++y){
                    low=std::min(low,shared.need[y].first);
                    high=std::max(high,shared.need[y].last);
                }
                begin=low;end=high+1;
            }
        }
    }
    static void run(Worker& worker) noexcept{
        auto& rows=worker.rows;
        try{
            rows.ensure(int(rows.stages.size())-1,worker.last-1);
        }catch(...){worker.failure=std::current_exception();}
    }
    static BandResults render(std::string_view code,int w,int h,const Job& j,size_t cap,
                              int bands,int first,int end){
        dimension(w);dimension(h);
        if(first<0||end>h||first>=end||bands<1||bands>64)
            throw std::invalid_argument("band partition");
        if(!j.src||!j.dst||j.src==j.dst||(!j.mask&&code.find('M')!=code.npos))
            throw std::invalid_argument("buffers");
        bands=std::min(bands,end-first);
        History shared;
        if(code.find('W')!=code.npos) shared.scan(j.flow,w,h);
        std::vector<Worker> jobs;
        jobs.reserve(bands);
        BandResults sums{0,0,bands};
        for(int k=0;k<bands;++k){
            const int lo=first+(end-first)*k/bands;
            const int hi=first+(end-first)*(k+1)/bands;
            jobs.emplace_back(code,w,h,cap,lo,hi);
            auto& job=jobs.back();
            bind(job,shared,j);
            size_t bytes=job.size*sizeof(Pixel);
            if(bytes>cap-sums.pixelsBytes) throw std::length_error("team pixel budget");
            sums.pixelsBytes+=bytes;
            sums.stageRows+=job.work;
        }
        // No writes before validation and allocation for every worker have succeeded.
        for(auto& job:jobs) job.rows.allocatePixels(job.size);
#ifdef _OPENMP
#pragma omp parallel for schedule(static,1) num_threads(bands) if(bands>1)
#endif
        for(int k=0;k<bands;++k) run(jobs[k]);
        for(auto& job:jobs) if(job.failure) std::rethrow_exception(job.failure);
        return sums;
    }
};
inline BandResults renderBands(std::string_view code,int w,int h,const Job& j,size_t cap,int bands){
    return BandAccess::render(code,w,h,j,cap,bands,0,h);
}
}
