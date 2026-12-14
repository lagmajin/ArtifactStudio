#include <QTemporaryDir>
#include <QString>

#include <gtest/gtest.h>

#include <cstdint>
#include <cstring>
#include <vector>

import Codec.MFEncoder;

namespace {

using ArtifactCore::MFEncoder;

TEST(MFEncoderContractTest, RejectsOddDimensions)
{
    MFEncoder encoder;
    EXPECT_FALSE(encoder.open(QStringLiteral("ignored.mp4"), 63, 64, 30.0));
    EXPECT_TRUE(encoder.lastError().contains(QStringLiteral("even")))
        << encoder.lastError().toStdString();
    EXPECT_FALSE(encoder.isOpen());
}

TEST(MFEncoderContractTest, WriteBeforeOpenFails)
{
    MFEncoder encoder;
    const std::uint8_t pixel[4] = {0, 0, 0, 255};
    EXPECT_FALSE(encoder.writeFrame(pixel, 4, 0, 333333));
    EXPECT_TRUE(encoder.lastError().contains(QStringLiteral("not open")))
        << encoder.lastError().toStdString();
    EXPECT_FALSE(encoder.finalize());
}

TEST(MFEncoderContractTest, WritesFramesAndFinalizesMp4)
{
    QTemporaryDir directory;
    ASSERT_TRUE(directory.isValid());
    const QString outputPath = directory.filePath(QStringLiteral("roundtrip.mp4"));

    MFEncoder encoder;
    ASSERT_TRUE(encoder.open(outputPath, 64, 64, 30.0))
        << encoder.lastError().toStdString();
    EXPECT_TRUE(encoder.isOpen());

    // First frame: tightly packed. Second frame: padded stride.
    std::vector<std::uint8_t> packed(64 * 64 * 4, 0);
    for (size_t i = 3; i < packed.size(); i += 4) {
        packed[i] = 255;
    }
    ASSERT_TRUE(encoder.writeFrame(packed.data(), 64 * 4, 0, 333333))
        << encoder.lastError().toStdString();

    const int paddedStride = 64 * 4 + 16;
    std::vector<std::uint8_t> padded(static_cast<size_t>(paddedStride) * 64, 0xEE);
    for (int y = 0; y < 64; ++y) {
        std::uint8_t* row = padded.data() + static_cast<size_t>(y) * paddedStride;
        for (int x = 0; x < 64; ++x) {
            row[x * 4 + 0] = 200;
            row[x * 4 + 1] = 100;
            row[x * 4 + 2] = 50;
            row[x * 4 + 3] = 255;
        }
    }
    ASSERT_TRUE(encoder.writeFrame(padded.data(), paddedStride, 333333, 333333))
        << encoder.lastError().toStdString();

    // Non-decreasing timestamps are enforced.
    EXPECT_FALSE(encoder.writeFrame(packed.data(), 64 * 4, 100000, 333333));

    ASSERT_TRUE(encoder.finalize()) << encoder.lastError().toStdString();
    EXPECT_FALSE(encoder.isOpen());

    QFileInfo info(outputPath);
    ASSERT_TRUE(info.exists());
    ASSERT_GT(info.size(), 0);

    QFile file(outputPath);
    ASSERT_TRUE(file.open(QIODevice::ReadOnly));
    const QByteArray header = file.read(64);
    EXPECT_TRUE(header.contains("ftyp"))
        << "output does not look like MP4: " << header.left(16).toStdString();
}

}  // namespace
