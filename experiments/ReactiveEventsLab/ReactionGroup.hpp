#pragma once

#include "AutomationReaction.hpp"

namespace Artifact::ReactiveLab {

// The caller resolves layer/property paths to dense slots once per edit.
// Pointers are borrowed only for prepare(). A slot has one writer per group.
struct ReactionBinding {
    std::size_t slot;
    const ArtifactCore::AutomationClipPattern* pattern;
    double gain = 1.0;
    Tick delay = 0;
    Overlap overlap = Overlap::Restart;
    ClipValues values = ClipValues::RelativeToStart;
};

template<std::size_t Slots, std::size_t Capacity, std::size_t MaxVoices = 16>
class ReactionGroup {
    static_assert(Slots > 0);
    struct Channel {
        AutomationReaction<Capacity, MaxVoices> reaction;
        double gain = 1.0;
        Tick delay = 0;
        bool assigned = false;
    };
    Channel channels_[Slots]{};
    bool ready_ = false;

public:
    // Markers are sorted composition ticks shared by all channels. Each clip
    // needs its own accepted starts because Ignore depends on clip duration.
    template<class TickRange, class Bindings>
    [[nodiscard]] PrepareResult prepare(const TickRange& starts, Tick ticksPerSecond,
                                        const Bindings& bindings) {
        if (ticksPerSecond <= 0) return PrepareResult::InvalidRate;
        ReactionGroup next;
        for (const ReactionBinding& binding : bindings) {
            if (binding.slot >= Slots || !binding.pattern ||
                !std::isfinite(binding.gain) || binding.delay < 0)
                return PrepareResult::InvalidBinding;
            auto& channel = next.channels_[binding.slot];
            if (channel.assigned) return PrepareResult::DuplicateSlot;
            const auto status = channel.reaction.prepare(
                starts, [](Tick t) { return t; }, *binding.pattern,
                ticksPerSecond, binding.overlap, binding.values);
            if (status != PrepareResult::Ready) return status;
            channel.gain = binding.gain;
            channel.delay = binding.delay;
            channel.assigned = true;
        }
        next.ready_ = true;
        *this = std::move(next);
        return PrepareResult::Ready;
    }

    // Every output is written, including bypassed slots. A failed channel
    // returns its base and does not suppress other channels.
    [[nodiscard]] bool sample(Tick t, const double (&base)[Slots],
                               Sample (&out)[Slots]) const {
        bool valid = ready_;
        for (std::size_t i = 0; i < Slots; ++i) {
            const auto& channel = channels_[i];
            const bool usable = ready_ && std::isfinite(base[i]);
            // Earlier than the first representable marker after shifting.
            if (!usable || !channel.assigned ||
                t < (std::numeric_limits<Tick>::min)() + channel.delay) {
                out[i] = {base[i], 0, usable};
            } else {
                out[i] = channel.reaction.sample(t - channel.delay, base[i], channel.gain);
            }
            valid = valid && out[i].valid;
        }
        return valid;
    }
};

} // namespace Artifact::ReactiveLab
