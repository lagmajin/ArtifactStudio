#include <gtest/gtest.h>
#include <cmath>
#include <cstdint>
import Frame.Rate;
import Frame.Position;
import Frame.Time;
import Frame.Range;
import Frame.Offset;

TEST(FrameStudy, PublicArithmetic) {
    using namespace ArtifactCore;
    for (int n = -1000; n <= 1000; ++n) {
        const int k = n % 13;
        const FrameTime time(n);
        EXPECT_EQ((time + k).frame(), n + k);
        EXPECT_EQ((time - k).frame(), n - k);
        const FramePosition p(n);
        EXPECT_EQ((p + k).framePosition(), n + k);
        EXPECT_EQ((p - k).framePosition(), n - k);
        const FrameOffset delta(n);
        EXPECT_EQ((delta * k).value(), n * k);
        if (k) EXPECT_EQ((delta / k).value(), n / k);
        EXPECT_EQ((delta + FrameOffset(k)).value(), n + k);
        EXPECT_EQ((delta - FrameOffset(k)).value(), n - k);
        const FrameRange span(n, n + 15);
        EXPECT_EQ(span.duration(), 15);
        EXPECT_EQ(span.contains(n + k), k >= 0);
        EXPECT_EQ(span.overlaps(FrameRange(n + k, n + k + 2)), k >= -2);
        for (double fps : {0.5, 23.976, 24., 29.97, 59.94, 60.5}) {
            EXPECT_EQ(FrameRate::storageScaleForFps(fps), std::llround(fps));
            EXPECT_DOUBLE_EQ(p.toSeconds(fps), n / fps);
            EXPECT_EQ(FramePosition::fromSeconds(n / fps, fps).framePosition(), n);
        }
    }
}

int main(int argc, char** argv) {
    testing::InitGoogleTest(&argc, argv);
    return RUN_ALL_TESTS();
}
