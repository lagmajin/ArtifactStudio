#include <gtest/gtest.h>

import Artifact.Widgets.CompositionRenderController;

namespace {

using Artifact::CompositionRefiningState;
using Artifact::CompositionRefiningTracker;

} // namespace

TEST(CompositionRefiningTrackerTest, FreshTrackerIsIdle)
{
    const CompositionRefiningTracker tracker;
    EXPECT_EQ(tracker.state(), CompositionRefiningState::Idle);
    EXPECT_EQ(tracker.progressPercent(), 0);
    EXPECT_EQ(tracker.durationMs(1234), 0);
}

TEST(CompositionRefiningTrackerTest, BeginIsIndeterminateUntilTilesKnown)
{
    CompositionRefiningTracker tracker;
    tracker.begin();
    EXPECT_EQ(tracker.state(), CompositionRefiningState::Refining);
    EXPECT_EQ(tracker.progressPercent(), -1);

    tracker.accumulate(0, 0);
    EXPECT_EQ(tracker.progressPercent(), -1);

    tracker.accumulate(0, 10);
    EXPECT_EQ(tracker.progressPercent(), 0);
}

TEST(CompositionRefiningTrackerTest, AccumulateComputesPercent)
{
    CompositionRefiningTracker tracker;
    tracker.begin();

    tracker.accumulate(8, 8);
    EXPECT_EQ(tracker.progressPercent(), 50);

    tracker.accumulate(8, 0);
    EXPECT_EQ(tracker.progressPercent(), 100);
}

TEST(CompositionRefiningTrackerTest, AccumulateIgnoredWhenNotRefining)
{
    CompositionRefiningTracker tracker;
    tracker.accumulate(10, 0);
    EXPECT_EQ(tracker.state(), CompositionRefiningState::Idle);
    EXPECT_EQ(tracker.progressPercent(), 0);

    tracker.begin();
    tracker.accumulate(4, 4);
    tracker.complete(300);
    ASSERT_EQ(tracker.state(), CompositionRefiningState::Completed);

    tracker.accumulate(10, 10);
    EXPECT_EQ(tracker.state(), CompositionRefiningState::Completed);
    EXPECT_EQ(tracker.progressPercent(), 100);
    EXPECT_EQ(tracker.durationMs(9999), 300);
}

TEST(CompositionRefiningTrackerTest, CompleteRecordsDurationAndExpiresAfterFlash)
{
    CompositionRefiningTracker tracker;
    tracker.begin();
    tracker.accumulate(4, 4);
    tracker.complete(400);

    ASSERT_EQ(tracker.state(), CompositionRefiningState::Completed);
    EXPECT_EQ(tracker.progressPercent(), 100);
    EXPECT_EQ(tracker.durationMs(99999), 400);

    tracker.expireIfNeeded(400 + CompositionRefiningTracker::kFlashDurationMs - 1);
    EXPECT_EQ(tracker.state(), CompositionRefiningState::Completed);

    tracker.expireIfNeeded(400 + CompositionRefiningTracker::kFlashDurationMs);
    EXPECT_EQ(tracker.state(), CompositionRefiningState::Idle);
    EXPECT_EQ(tracker.progressPercent(), 0);
    EXPECT_EQ(tracker.durationMs(99999), 0);
}

TEST(CompositionRefiningTrackerTest, CancelResetsEverything)
{
    CompositionRefiningTracker tracker;
    tracker.begin();
    tracker.accumulate(4, 4);
    tracker.complete(250);
    ASSERT_EQ(tracker.state(), CompositionRefiningState::Completed);

    tracker.cancel();
    EXPECT_EQ(tracker.state(), CompositionRefiningState::Idle);
    EXPECT_EQ(tracker.progressPercent(), 0);
    EXPECT_EQ(tracker.durationMs(1000), 0);

    tracker.begin();
    tracker.accumulate(2, 6);
    tracker.cancel();
    EXPECT_EQ(tracker.state(), CompositionRefiningState::Idle);
    EXPECT_EQ(tracker.progressPercent(), 0);
}

TEST(CompositionRefiningTrackerTest, BeginResetsAccumulators)
{
    CompositionRefiningTracker tracker;
    tracker.begin();
    tracker.accumulate(8, 8);
    ASSERT_EQ(tracker.progressPercent(), 50);

    tracker.begin();
    EXPECT_EQ(tracker.state(), CompositionRefiningState::Refining);
    EXPECT_EQ(tracker.progressPercent(), -1);
}

TEST(CompositionRefiningTrackerTest, NegativeTileCountsAreClamped)
{
    CompositionRefiningTracker tracker;
    tracker.begin();

    tracker.accumulate(-5, -3);
    EXPECT_EQ(tracker.progressPercent(), -1);

    tracker.accumulate(-5, 10);
    EXPECT_EQ(tracker.progressPercent(), 0);

    tracker.accumulate(5, -1);
    EXPECT_EQ(tracker.progressPercent(), 50);
}

TEST(CompositionRefiningTrackerTest, DurationWhileRefiningUsesSuppliedElapsed)
{
    CompositionRefiningTracker tracker;
    tracker.begin();
    EXPECT_EQ(tracker.durationMs(1234), 1234);

    tracker.complete(500);
    EXPECT_EQ(tracker.durationMs(9999), 500);
}

TEST(CompositionRefiningTrackerTest, ExpireIsNoOpOutsideCompleted)
{
    CompositionRefiningTracker tracker;
    tracker.expireIfNeeded(100000);
    EXPECT_EQ(tracker.state(), CompositionRefiningState::Idle);

    tracker.begin();
    tracker.expireIfNeeded(100000);
    EXPECT_EQ(tracker.state(), CompositionRefiningState::Refining);
}
