#pragma once
#include <cmath>
#include <cstdint>

namespace iae::storage {
enum class Format : unsigned { Original, HalfGuard, FixedRGB, LocalRGB };
struct Profile {
    unsigned width, height;
    // Host fingerprints for device/driver, graph/parameters and validated input class.
    std::uint64_t device, graph, content;
    constexpr bool operator==(const Profile&) const = default;
};
struct Source {
    Profile profile;
    std::uint64_t identity, revision;
    constexpr bool operator==(const Source&) const = default;
};
struct Prepared {
    Source source;
    Format format;
};
struct Error {
    double rgb, alpha, display, temporal;
};
struct Measurement {
    Profile profile;
    Format format;
    unsigned kernel;
    double readyP95, buildAndRunP95; // milliseconds; zero means unmeasured
    Error peak;
    bool validated, bitExact;
};
struct Request {
    Source source;
    Error limits;
    std::uint64_t maxAuxBytes; // per candidate, not the entire graph
    bool exact;
};
struct Selection {
    const Measurement* row{};
    double p95{};
    bool build{};
};
constexpr std::uint64_t bytes(Format f,unsigned w,unsigned h) noexcept {
    // Supported 2D image extents only. Excludes allocator padding and original image.
    if(!w || !h || w>65536 || h>65536) return UINT64_MAX;
    const auto pixels=std::uint64_t(w)*h;
    switch(f){
    case Format::Original: return 0;
    case Format::HalfGuard: return 8*pixels;
    case Format::FixedRGB: return 4*pixels;
    case Format::LocalRGB: return 4*pixels+32ull*((w+15)/16)*((h+15)/16);
    }
    return UINT64_MAX;
}
inline bool fits(Error e,Error limit) noexcept {
    auto ok=[](double v,double m){
        return std::isfinite(v) && std::isfinite(m) && 0<=v && v<=m;
    };
    return ok(e.rgb,limit.rgb) && ok(e.alpha,limit.alpha)
        && ok(e.display,limit.display) && ok(e.temporal,limit.temporal);
}
// Borrowed result. The caller owns the measurement table and resource lifetimes.
// A null result means no validated plan: retain the original graph.
inline Selection choose(Request q,const Measurement* rows,unsigned count,
                        const Prepared* available=nullptr,unsigned size=0) noexcept {
    Selection best{};
    const auto& p=q.source.profile;
    if(!rows || (!available && size) || !p.device || !p.graph || !p.content ||
       !q.source.identity || !q.source.revision)
        return best;
    for(unsigned i=0;i<count;++i){
        const auto& r=rows[i];
        const auto cost=bytes(r.format,p.width,p.height);
        if(!r.validated || r.profile!=p || cost==UINT64_MAX || cost>q.maxAuxBytes ||
           (q.exact && !r.bitExact) || !fits(r.peak,q.limits)) continue;
        bool build=r.format!=Format::Original;
        for(unsigned j=0;build && j<size;++j)
            if(available[j].source==q.source && available[j].format==r.format) build=false;
        const double t=build?r.buildAndRunP95:r.readyP95;
        if(!std::isfinite(t) || t<=0) continue;
        if(!best.row || t<best.p95) best={&r,t,build};
    }
    return best;
}
} // namespace iae::storage
