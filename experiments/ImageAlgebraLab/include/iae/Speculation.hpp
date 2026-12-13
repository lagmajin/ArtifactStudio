#pragma once
#include <cmath>

namespace iae::speculation {
// One history per device, resolution, predictor and effect configuration.
// Observe the counterfactual hit even when no speculative work was submitted.
class History {
    struct Sample { double ms; bool miss; };
    Sample samples_[16]{};
    unsigned next_{}, count_{};
public:
    void reset() noexcept { next_=count_=0; }
    [[nodiscard]] bool recentHitStreak() const noexcept {
        if(count_<3) return false;
        for(unsigned i=1;i<=3;i++)
            if(samples_[(next_+16-i)%16].miss) return false;
        return true;
    }
    void observe(bool hit,double actualGpuMs) noexcept {
        if(!std::isfinite(actualGpuMs) || actualGpuMs<=0){reset();return;}
        samples_[next_]={actualGpuMs,!hit};
        next_=(next_+1)%16;
        if(count_<16) ++count_;
    }
    [[nodiscard]] bool allow(double slackMs,bool exclusive,bool continuous,bool pending) const noexcept {
        if(!exclusive || !continuous || pending || count_<8 ||
           !std::isfinite(slackMs) || slackMs<=0) return false;
        unsigned errors=0;
        double total=0;
        for(unsigned i=0;i<count_;i++){
            errors+=samples_[i].miss;
            total+=samples_[i].ms;
        }
        // Penalize one additional miss and reserve 10% scheduling margin.
        return errors*4<=count_ &&
               slackMs>total/count_*((errors+1.)/(count_+1.)+.10);
    }
};
}
