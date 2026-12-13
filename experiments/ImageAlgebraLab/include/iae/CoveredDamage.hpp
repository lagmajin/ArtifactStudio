#pragma once
#include "Damage.hpp"

namespace iae::damage {
// A fixed full-height foreground on [0,right) before the stencil.
// Its identity, bounds and opacity belong to effectRevision.
struct LeftCover {
    int right;
    float alpha;
    bool fixedIndependentOver;
};
[[nodiscard]] inline bool buildVisible(State old, State now, Change change,
                                       int radius, LeftCover cover, Plan& result) noexcept {
    if (cover.fixedIndependentOver && cover.alpha==1.f &&
        cover.right>0 && cover.right<=now.key.width) {
        old.panel.x=std::max(old.panel.x,cover.right);
        now.panel.x=std::max(now.panel.x,cover.right);
    }
    return build(old,now,change,radius,false,result);
}
}
