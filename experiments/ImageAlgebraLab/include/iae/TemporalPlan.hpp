#pragma once
#include "Damage.hpp"
#include <cmath>

namespace iae::damage {
// Profile one device, graph, resolution and coverage class at a time.
// Full overwrite paths are always available. Partial writes require a
// completed previous output. Two also needs a matching composite cache.
enum class Path { Reference, Whole, Two, Partial, Envelope, Copy };
struct Access {
    bool previousOutput, writableInPlace, compositeValid, canCopy;
};
struct Profile {
    double p95[6]; // ms, nonpositive or nonfinite = missing
};
inline int coverage(const Plan& p, unsigned total) noexcept {
    if (!total || p.reset || p.tiles>=total) return 0;
    if (16ull*p.tiles<=total) return 1;
    return 3ull*p.tiles<=total ? 2 : 3;
}
inline Path selectPath(const Plan& p, unsigned total, Access a, const Profile& profile) noexcept {
    auto cost=[&](int i) {
        const double t=profile.p95[i];
        return std::isfinite(t) && t>0 ? t : 0.;
    };
    if (!cost(0)) return Path::Reference;
    int best=cost(1) && cost(1)<cost(0) ? 1 : 0;
    if (!a.previousOutput || !coverage(p,total)) return Path(best);
    double limit=.95*cost(best);
    for (int i=2;i<6;++i) {
        if (i==5 ? !a.canCopy : !a.writableInPlace) continue;
        if (i==2 && !a.compositeValid) continue;
        if (double t=cost(i); t && t<limit) {
            best=i;
            limit=t;
        }
    }
    return Path(best);
}
}
