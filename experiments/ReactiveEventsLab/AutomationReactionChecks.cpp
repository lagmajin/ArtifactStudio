#include "ReactionGroup.hpp"

namespace Artifact::ReactiveLab {

static bool checkReactionGroup() {
    ArtifactCore::AutomationClipPattern scale;
    scale.id = 1;
    scale.points = {{0.0, 100.f}, {0.5, 130.f}, {1.0, 100.f}};
    ArtifactCore::AutomationClipPattern fade;
    fade.id = 2;
    fade.points = {{0.0, 0.f}, {0.25, 1.f}, {0.5, 0.f}};
    constexpr Tick beats[]{0, 4};
    ReactionBinding bindings[]{
        {1, &fade, -0.25, 2, Overlap::Restart, ClipValues::Delta},
        {0, &scale, 0.5, 0, Overlap::Add}
    };
    ReactionGroup<3, 2, 2> group;
    const double base[]{70, 1, 42};
    Sample out[3]{};
    if (group.sample(4, base, out) || out[0].valid) return false;
    if (group.prepare(beats, 8, bindings) != PrepareResult::Ready) return false;
    if (!group.sample(4, base, out) || out[0].value != 85 || out[1].value != 0.75 ||
        out[2].value != 42 || out[2].voices != 0) return false;
    if (!group.sample(6, base, out) || out[0].voices != 2 ||
        out[1].voices != 1 || out[1].value != 1) return false;
    if (!group.sample(1, base, out) || out[1].voices != 0) return false;
    if (!group.sample((std::numeric_limits<Tick>::min)(), base, out) ||
        out[1].voices != 0) return false;

    // A failed second binding must not publish the first binding's new gain.
    bindings[0].gain = -1;
    bindings[1].slot = 1;
    if (group.prepare(beats, 8, bindings) != PrepareResult::DuplicateSlot) return false;
    bindings[1].slot = 0;
    scale.points.clear();
    return group.prepare(beats, 8, bindings) == PrepareResult::InvalidPattern &&
           group.sample(4, base, out) && out[0].value == 85 && out[1].value == 0.75;
}

// Callable from a host that already imports the ArtifactCore modules.
[[nodiscard]] bool checkAutomationReaction() {
    ArtifactCore::AutomationClipPattern clip;
    clip.id = 1;
    clip.points = {{0.0, 100.f}, {0.5, 130.f}, {1.0, 100.f}};
    constexpr Tick beats[]{0, 4};
    const auto tick = [](Tick t) { return t; };
    AutomationReaction<2, 2> track;
    if (track.prepare(beats, tick, clip, 8, Overlap::Add) != PrepareResult::Ready)
        return false;
    // At 6/8 s both voices contribute +15. At 8/8 only the second remains.
    const auto mixed = track.sample(6, 70, 0.5);
    if (!mixed.valid || mixed.voices != 2 || mixed.value != 85 ||
        track.sample(8, 70).voices != 1 || track.sample(8, 70).value != 100 ||
        track.sample(12, 70).value != 70 || track.sample(0, 70).value != 70)
        return false;

    clip.points[1].value = 140.f;
    if (track.sample(4, 70).value != 100 ||
        track.prepare(beats, tick, clip, 8, Overlap::Add) != PrepareResult::Ready ||
        track.sample(4, 70).value != 110)
        return false;

    // A 0.3 s clip at 8 ticks/s includes tick 2 but excludes tick 3.
    clip.points = {{0.0, 4.f}, {0.3, 4.f}};
    if (track.prepare(beats, tick, clip, 8, Overlap::Restart, ClipValues::Delta)
        != PrepareResult::Ready) return false;
    clip.points.clear();
    return track.prepare(beats, tick, clip, 8, Overlap::Restart)
               == PrepareResult::InvalidPattern &&
           track.sample(2, 10).value == 14 && track.sample(3, 10).voices == 0 &&
           checkReactionGroup();
}

} // namespace Artifact::ReactiveLab
