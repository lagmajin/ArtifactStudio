#pragma once

#include "MarkerReaction.hpp"
#include <cmath>
#include <string>
#include <utility>
#include <vector>

// Include at global scope in an ordinary C++20 translation unit.
import Animation.Value;

namespace Artifact::ReactiveLab {

enum class ClipValues { RelativeToStart, Delta };

template<std::size_t Capacity, std::size_t MaxVoices = 16>
class AutomationReaction {
    MarkerReaction<Capacity, MaxVoices> track_;
    ArtifactCore::AutomationClipPattern pattern_;
    Tick ticksPerSecond_ = 1;
    double reference_ = 0;

    // Find the first excluded tick using exactly the same mapping as sample().
    // This avoids extending a clip by one tick after floating-point multiplication.
    static constexpr Tick maxExactTick = Tick{1} << 53;
    static double seconds(Tick ticks, Tick rate) noexcept {
        return static_cast<double>(ticks) / static_cast<double>(rate);
    }

public:
    template<class Range, class StartOf>
    [[nodiscard]] PrepareResult prepare(const Range& markers, StartOf startOf,
                                        const ArtifactCore::AutomationClipPattern& source,
                                        Tick ticksPerSecond, Overlap policy,
                                        ClipValues values = ClipValues::RelativeToStart) {
        if (ticksPerSecond <= 0 || ticksPerSecond > maxExactTick)
            return PrepareResult::InvalidRate;
        if (source.points.empty() || source.points.size() > ArtifactCore::kMaxAutomationClipPoints)
            return PrepareResult::InvalidPattern;
        for (const auto& point : source.points) {
            if (!std::isfinite(point.time) || point.time < 0 || !std::isfinite(point.value))
                return PrepareResult::InvalidPattern;
        }

        // Snapshot on edit. Never hold a pointer into a mutable composition.
        auto clip = source;
        if (!ArtifactCore::sanitizeAutomationClipPattern(clip))
            return PrepareResult::InvalidPattern;
        const double end = clip.duration();
        if (end <= 0 || end > seconds(maxExactTick, ticksPerSecond))
            return PrepareResult::InvalidDuration;
        Tick first = 1, last = maxExactTick;
        while (first < last) {
            const Tick mid = first + (last - first) / 2;
            if (seconds(mid, ticksPerSecond) < end) first = mid + 1;
            else last = mid;
        }
        const double reference = values == ClipValues::RelativeToStart
            ? ArtifactCore::evaluateAutomationClipPattern(clip, 0.0) : 0.0;
        const auto status = track_.prepare(markers, startOf, first, policy);
        if (status != PrepareResult::Ready) return status;
        pattern_ = std::move(clip);
        ticksPerSecond_ = ticksPerSecond;
        reference_ = reference;
        return PrepareResult::Ready;
    }

    [[nodiscard]] Sample sample(Tick t, double base, double gain = 1.0) const {
        return track_.sample(t, base, gain, [this](Tick local) {
            return ArtifactCore::evaluateAutomationClipPattern(
                pattern_, seconds(local, ticksPerSecond_)) - reference_;
        });
    }
};

} // namespace Artifact::ReactiveLab
