#pragma once

#include <cstddef>
#include <cstdint>
#include <limits>

namespace Artifact::ReactiveLab {

using Tick = std::int64_t;
enum class Overlap { Restart, Add, Ignore };
enum class PrepareResult {
    Ready, InvalidDuration, Unsorted, Full, TooManyVoices, InvalidRate, InvalidPattern,
    InvalidBinding, DuplicateSlot
};

struct Sample {
    double value;
    std::size_t voices;
    bool valid;
};

// One prefiltered marker track for one scalar binding. Prepare off the render
// path, then share the completed snapshot read-only across frame requests.
template<std::size_t Capacity, std::size_t MaxVoices = 16>
class MarkerReaction {
    static_assert(Capacity > 0 && MaxVoices > 0);
    Tick starts_[Capacity]{};
    std::size_t count_ = 0;
    Tick duration_ = 0;
    Overlap policy_ = Overlap::Restart;

    // Called only for t >= start. Unsigned subtraction also covers negative
    // preroll and a span larger than the positive signed tick range.
    static constexpr std::uint64_t age(Tick t, Tick start) noexcept {
        return static_cast<std::uint64_t>(t) - static_cast<std::uint64_t>(start);
    }

    static constexpr bool finite(double x) noexcept {
        constexpr double limit = (std::numeric_limits<double>::max)();
        return x >= -limit && x <= limit;
    }

public:
    // Equal timestamps form a single event. On failure keep the prior snapshot.
    template<class Range, class StartOf>
    constexpr PrepareResult prepare(const Range& markers, StartOf startOf,
                                    Tick duration, Overlap policy) {
        if (duration <= 0) return PrepareResult::InvalidDuration;
        MarkerReaction next;
        next.duration_ = duration;
        next.policy_ = policy;
        Tick previous = 0;
        for (const auto& marker : markers) {
            const Tick t = startOf(marker);
            const auto n = next.count_;
            if (n && t < previous) return PrepareResult::Unsorted;
            if (n && t == previous) continue;
            previous = t;
            if (policy == Overlap::Ignore && n &&
                age(t, next.starts_[n - 1]) < static_cast<std::uint64_t>(duration))
                continue;
            if (policy == Overlap::Add && n >= MaxVoices &&
                age(t, next.starts_[n - MaxVoices]) < static_cast<std::uint64_t>(duration))
                return PrepareResult::TooManyVoices;
            if (n == Capacity) return PrepareResult::Full;
            next.starts_[next.count_++] = t;
        }
        *this = next;
        return PrepareResult::Ready;
    }

    // deltaAt receives clip-local ticks in [0, duration). It must be pure.
    template<class Curve>
    [[nodiscard]] constexpr Sample sample(Tick t, double base, double gain,
                                          const Curve& deltaAt) const {
        if (!duration_ || !finite(base) || !finite(gain)) return {base, 0, false};
        std::size_t lo = 0, hi = count_;
        while (lo < hi) {
            const auto mid = lo + (hi - lo) / 2;
            if (starts_[mid] <= t) lo = mid + 1;
            else hi = mid;
        }
        double sum = 0;
        std::size_t voices = 0;
        while (lo) {
            const auto local = age(t, starts_[--lo]);
            if (local >= static_cast<std::uint64_t>(duration_)) break;
            sum += deltaAt(static_cast<Tick>(local));
            ++voices;
            if (policy_ != Overlap::Add) break;
        }
        const double result = base + gain * sum;
        if (!finite(result)) return {base, 0, false};
        return {result, voices, true};
    }
};

} // namespace Artifact::ReactiveLab
