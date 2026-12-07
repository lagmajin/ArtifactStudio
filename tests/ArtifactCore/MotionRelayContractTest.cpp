// Opt-in, header-only CPU contract; no application/module closure is required.
#include "../../ArtifactCore/include/Animation/MotionRelay.hpp"

#include <cmath>
#include <cstdio>
#include <initializer_list>
#include <limits>

using namespace ArtifactCore::Experimental::MotionRelay;

#define CHECK(condition) do { \
    ++checks; \
    if (!(condition)) { \
        std::fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #condition); \
        return 1; \
    } \
} while (false)

namespace {
bool near(double actual, double expected) {
    return std::abs(actual - expected) < 1e-12;
}

bool same(Channels a, Channels b) {
    return a.positionX == b.positionX && a.positionY == b.positionY &&
           a.rotationDegrees == b.rotationDegrees && a.scaleX == b.scaleX &&
           a.scaleY == b.scaleY;
}
} // namespace

int main() {
    int checks = 0;
    Settings settings;
    settings.startSeconds = 2;
    settings.delaySeconds = 0.25;
    settings.unitsPerSecond = 5;
    settings.frequencyHz = 1;
    settings.dampingPerSecond = 0;
    settings.amplitude = {10, -20, 30, 0.1, -0.2};
    Target targets[]{{10, {3, 4}, 2}, {20, {0, 0}, 0}};
    Route routes[2];
    routes[0].targetId = 999;

    // Capacity/invalid-input failures are atomic, including a bad LAST target.
    auto result = prepare(settings, targets, std::span<Route>{routes, 1});
    CHECK(result.status == Status::Defer && result.count == 0);
    CHECK(routes[0].targetId == 999);
    targets[1].id = 10;
    CHECK(prepare(settings, targets, routes).status == Status::InvalidInput);
    CHECK(routes[0].targetId == 999);
    targets[1].id = 9;
    CHECK(prepare(settings, targets, routes).status == Status::InvalidInput);
    targets[1].id = 0;
    CHECK(prepare(settings, targets, routes).status == Status::InvalidInput);
    targets[1].id = 20;
    const double nan = std::numeric_limits<double>::quiet_NaN();
    const double inf = std::numeric_limits<double>::infinity();
    targets[1].position.x = nan;
    CHECK(prepare(settings, targets, routes).status == Status::InvalidInput);
    CHECK(routes[0].targetId == 999);
    targets[1].position.x = 0;

    result = prepare(settings, targets, routes);
    CHECK(result.status == Status::Ready && result.count == 2);
    CHECK(routes[0].targetId == 10 && routes[1].targetId == 20);
    CHECK(routes[0].arrivalSeconds == 3.25);
    CHECK(routes[1].arrivalSeconds == 2.25);
    CHECK(prepare(settings, {}, {}).status == Status::Ready);

    Route staging[2];
    CHECK(prepareStaging(settings, targets, std::span<Route>{staging, 1}).status == Status::Defer);
    CHECK(staging[0].targetId == 0);
    CHECK(prepareStaging(settings, targets, staging).count == 2);
    CHECK(staging[0].arrivalSeconds == routes[0].arrivalSeconds);
    CHECK(same(evaluate(staging[0], 3.5).delta, evaluate(routes[0], 3.5).delta));
    targets[1].id = targets[0].id;
    CHECK(prepareStaging(settings, targets, staging).status == Status::InvalidInput);
    CHECK(routes[1].targetId == 20);
    targets[1].id = 20;

    // Arrival/end are exactly zero; the independently calculated quarter-cycle
    // response checks all five channel units and signs, not just repeatability.
    for (double time : {-100.0, 3.0, 3.25, 4.25, 100.0}) {
        const auto sample = evaluate(routes[0], time);
        CHECK(sample.status == Status::Ready && same(sample.delta, {}));
    }
    const auto quarter = evaluate(routes[0], 3.5);
    CHECK(quarter.status == Status::Ready);
    CHECK(near(quarter.delta.positionX, 10 * 0.5625));
    CHECK(near(quarter.delta.positionY, -20 * 0.5625));
    CHECK(near(quarter.delta.rotationDegrees, 30 * 0.5625));
    CHECK(near(quarter.delta.scaleX, 0.1 * 0.5625));
    CHECK(near(quarter.delta.scaleY, -0.2 * 0.5625));
    CHECK(evaluate(routes[0], 4.0).delta.positionX < 0);
    CHECK(std::abs(evaluate(routes[0], 4.25 - 1e-6).delta.positionX) < 1e-12);

    // Arbitrary seek order/fractional frame times never advances hidden state.
    const Route frozen = routes[0];
    for (double time : {4.0, 3.5, -10.0, 3.5, 100.0, 3.5}) {
        CHECK(evaluate(routes[0], time).status == Status::Ready);
    }
    CHECK(same(evaluate(routes[0], 84.0 / 24.0).delta, quarter.delta));
    CHECK(same(evaluate(routes[0], 84.5 / 24.0).delta,
               evaluate(frozen, 84.5 / 24.0).delta));
    CHECK(routes[0].arrivalSeconds == frozen.arrivalSeconds);
    CHECK(same(routes[0].amplitude, settings.amplitude));

    // The route is an independent snapshot, not a reference to authoring data.
    targets[0].position = {100, 200};
    settings.amplitude.positionX = 123;
    CHECK(same(evaluate(routes[0], 3.5).delta, quarter.delta));
    settings.amplitude.positionX = 10;
    targets[0].position = {3, 4};
    settings.attenuationPerUnit = std::log(2.0) / 5;
    settings.dampingPerSecond = std::log(2.0) / 0.25;
    CHECK(prepare(settings, targets, routes).status == Status::Ready);
    CHECK(near(evaluate(routes[0], 3.5).delta.positionX, 10 * 0.5625 / 4));

    // Explicit order is independent of ID/position; duplicate orders are legal.
    settings.propagation = Propagation::Order;
    settings.secondsPerOrder = 0.5;
    settings.attenuationPerUnit = std::log(2.0);
    CHECK(prepare(settings, targets, routes).status == Status::Ready);
    CHECK(routes[0].arrivalSeconds == 3.25 && routes[1].arrivalSeconds == 2.25);
    CHECK(near(routes[0].amplitude.positionX, 2.5));
    targets[1].order = 2;
    CHECK(prepare(settings, targets, routes).status == Status::Ready);
    CHECK(routes[0].arrivalSeconds == routes[1].arrivalSeconds);
    settings.secondsPerOrder = 0;
    CHECK(prepare(settings, targets, routes).status == Status::Ready);
    CHECK(routes[0].arrivalSeconds == 2.25);

    settings.amount = 0;
    CHECK(prepare(settings, targets, routes).status == Status::Ready);
    CHECK(same(evaluate(routes[0], 2.5).delta, {}));
    settings.amount = -1;
    settings.attenuationPerUnit = 0;
    settings.dampingPerSecond = 0;
    CHECK(prepare(settings, targets, routes).status == Status::Ready);
    CHECK(near(evaluate(routes[0], 2.5).delta.positionX, -10 * 0.5625));
    settings.frequencyHz = 0;
    CHECK(prepare(settings, targets, routes).status == Status::Ready);
    CHECK(same(evaluate(routes[0], 2.5).delta, {}));

    // Reject nonfinite/negative settings instead of publishing poisoned data.
    const Settings good;
    for (double bad : {nan, inf, -inf}) {
        for (int field = 0; field < 13; ++field) {
            Settings invalid = good;
            switch (field) {
            case 0: invalid.origin.x = bad; break;
            case 1: invalid.origin.y = bad; break;
            case 2: invalid.startSeconds = bad; break;
            case 3: invalid.delaySeconds = bad; break;
            case 4: invalid.unitsPerSecond = bad; break;
            case 5: invalid.secondsPerOrder = bad; break;
            case 6: invalid.attenuationPerUnit = bad; break;
            case 7: invalid.durationSeconds = bad; break;
            case 8: invalid.frequencyHz = bad; break;
            case 9: invalid.dampingPerSecond = bad; break;
            case 10: invalid.amount = bad; break;
            case 11: invalid.amplitude.positionX = bad; break;
            case 12: invalid.amplitude.scaleY = bad; break;
            }
            CHECK(prepare(invalid, targets, routes).status == Status::InvalidInput);
        }
        CHECK(evaluate(frozen, bad).status == Status::InvalidInput);
    }
    for (int field = 0; field < 7; ++field) {
        Settings invalid = good;
        switch (field) {
        case 0: invalid.delaySeconds = -1; break;
        case 1: invalid.unitsPerSecond = 0; break;
        case 2: invalid.secondsPerOrder = -1; break;
        case 3: invalid.attenuationPerUnit = -1; break;
        case 4: invalid.durationSeconds = 0; break;
        case 5: invalid.frequencyHz = -1; break;
        case 6: invalid.dampingPerSecond = -1; break;
        }
        CHECK(prepare(invalid, targets, routes).status == Status::InvalidInput);
    }
    Settings invalid = good;
    invalid.propagation = static_cast<Propagation>(255);
    CHECK(prepare(invalid, targets, routes).status == Status::InvalidInput);
    CHECK(evaluate({}, 0).status == Status::InvalidInput);
    Route badRoute = frozen;
    badRoute.amplitude.scaleX = nan;
    CHECK(evaluate(badRoute, 3.5).status == Status::InvalidInput);

    // Finite inputs can overflow derived time/distance/amplitude/phase values.
    const double huge = std::numeric_limits<double>::max();
    invalid = good;
    invalid.startSeconds = huge;
    CHECK(prepare(invalid, targets, routes).status == Status::InvalidInput);
    invalid = good;
    invalid.durationSeconds = huge;
    invalid.frequencyHz = 2;
    CHECK(prepare(invalid, targets, routes).status == Status::InvalidInput);
    invalid = good;
    invalid.amount = huge;
    invalid.amplitude.positionX = huge;
    CHECK(prepare(invalid, targets, routes).status == Status::InvalidInput);
    invalid = good;
    invalid.origin.x = -huge;
    targets[1].position.x = huge;
    CHECK(prepare(invalid, targets, routes).status == Status::InvalidInput);
    targets[1].position.x = 0;
    invalid = good;
    invalid.attenuationPerUnit = huge;
    CHECK(prepare(invalid, targets, routes).status == Status::Ready);
    CHECK(same(routes[0].amplitude, {}));

    // Capacity is a hard bound with caller-owned buffers, not auto-expansion.
    static Target many[MaxTargets + 1];
    static Route storage[MaxTargets];
    for (std::size_t i = 0; i < MaxTargets + 1; ++i) many[i].id = i + 1;
    CHECK(prepare(good, std::span<const Target>{many, MaxTargets}, storage).count == MaxTargets);
    storage[0].targetId = 999;
    CHECK(prepare(good, many, storage).status == Status::InvalidInput);
    CHECK(storage[0].targetId == 999);

    std::printf("Motion Relay: %d contract checks passed\n", checks);
    return 0;
}
