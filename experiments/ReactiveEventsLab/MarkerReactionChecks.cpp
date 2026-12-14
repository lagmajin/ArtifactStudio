#include "MarkerReaction.hpp"

namespace {
using namespace Artifact::ReactiveLab;

constexpr auto start = [](Tick t) { return t; };
constexpr auto decay = [](Tick age) { return (8 - age) / 8.0; };

constexpr bool checkOverlap(Overlap policy, double expected, std::size_t voices) {
    MarkerReaction<3, 2> track;
    constexpr Tick beats[]{10, 14, 14, 18};
    if (track.prepare(beats, start, 8, policy) != PrepareResult::Ready) return false;
    const auto at = [&](Tick t) { return track.sample(t, 100, 16, decay); };
    const auto direct = at(16);
    return direct.valid && direct.value == expected && direct.voices == voices &&
           at(26).voices == 0 && at(26).value == 100 &&
           at(18).value == (policy == Overlap::Add ? 124 : 116) &&
           at(10).value == 116 && at(9).voices == 0 && at(16).value == expected;
}

static_assert(checkOverlap(Overlap::Restart, 112, 1));
static_assert(checkOverlap(Overlap::Add, 116, 2));
static_assert(checkOverlap(Overlap::Ignore, 104, 1));

constexpr bool checkEdits() {
    MarkerReaction<2, 1> track;
    constexpr Tick original[]{-4};
    constexpr Tick moved[]{4};
    constexpr Tick dense[]{1, 2};
    constexpr Tick unordered[]{5, 3};
    constexpr Tick excess[]{0, 8, 16};
    const auto prepare = [&](const auto& ticks) {
        return track.prepare(ticks, start, 8, Overlap::Add);
    };
    return !track.sample(0, 100, 16, decay).valid &&
           prepare(original) == PrepareResult::Ready &&
           prepare(dense) == PrepareResult::TooManyVoices &&
           prepare(unordered) == PrepareResult::Unsorted &&
           prepare(excess) == PrepareResult::Full &&
           track.sample(0, 100, 16, decay).value == 108 &&
           prepare(moved) == PrepareResult::Ready &&
           track.sample(0, 100, 16, decay).value == 100 &&
           track.sample(4, 70, -10, decay).value == 60;
}
static_assert(checkEdits());
} // namespace
