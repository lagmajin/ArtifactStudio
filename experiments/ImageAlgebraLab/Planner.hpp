#pragma once
#include <cmath>
#include <cstdint>
#include <limits>

namespace iae {
// Host provides validated, contiguous alternatives for a single chain.
// Edge time includes the transition into this edge. All boundaries have
// identical format, resource state and lifetime policy. Cold planning only.
enum class Quality : std::uint8_t { Exact, Bounded, Perceptual };
enum class Kernel : std::uint8_t { Original, Separate, Inline, Fold, Tile, Shared, Ordered };
struct Edge {
    unsigned first, end; // half-open
    Quality quality;
    Kernel kernel;
    double microseconds;
    std::uint64_t peakBytes; // includes live input/output
    bool validated;
    unsigned sharedBytes{};
};
struct Plan {
    unsigned count{};
    unsigned indices[128]{};
    double cost{};
};
[[nodiscard]] inline bool partition(unsigned nodes, const Edge* edges,
                                    unsigned count, Quality limit,
                                    std::uint64_t budget, Plan& out,
                                    unsigned sharedLimit = 0) noexcept {
    out = {};
    if (!nodes || nodes > 128 || !edges || count > 4096) return false;
    double best[129]{};
    unsigned via[129]{};
    for (unsigned end = 1; end <= nodes; ++end) {
        best[end] = std::numeric_limits<double>::infinity();
        for (unsigned i = 0; i < count; ++i) {
            const auto& e = edges[i];
            if (e.end != end || e.first >= end || !e.validated ||
                e.quality > limit || e.peakBytes > budget || e.sharedBytes > sharedLimit ||
                !(e.microseconds > 0)) continue;
            const double cost = best[e.first] + e.microseconds;
            if (cost < best[end]) {
                best[end] = cost;
                via[end] = i;
            }
        }
    }
    if (!std::isfinite(best[nodes])) return false;
    out.cost = best[nodes];
    for (unsigned j = nodes; j; j = edges[via[j]].first) ++out.count;
    unsigned pos = out.count;
    for (unsigned j = nodes; j; j = edges[via[j]].first)
        out.indices[--pos] = via[j];
    return true;
}
}
