#include <gtest/gtest.h>
#include <QColor>
#include <array>

import ImageProcessing.ColorTransform.Fill;

using namespace ArtifactCore;

TEST(DSolidFillContractTest, RowsMatchPixelOperation)
{
    SolidFillSettings settings;
    settings.color = QColor(31, 127, 239);
    SolidFillProcessor processor;
    for (float opacity : {-1.0f, 0.0f, 0.25f, 1.0f, 2.0f}) {
        for (bool preserve : {false, true}) {
            settings.opacity = opacity;
            settings.preserveAlpha = preserve;
            processor.setSettings(settings);
            std::array<float, 16> pixels{0, 0.2f, 1.5f, 0.4f, 1, 0, -0.2f, 0,
                                         0.1f, 0.3f, 0.7f, 1, 2, 1, 0, 0.5f};
            auto expected = pixels;
            for (int i = 8; i < 16; i += 4)
                processor.applyPixel(expected[i+2], expected[i+1], expected[i], expected[i+3]);
            processor.applyRow(pixels.data(), 2, 2, 1);
            for (int i = 0; i < 16; ++i) EXPECT_FLOAT_EQ(pixels[i], expected[i]);
            processor.applyRow(pixels.data(), 2, 2, -1);
            processor.applyRow(pixels.data(), 2, 2, 2);
            for (int i = 0; i < 16; ++i) EXPECT_FLOAT_EQ(pixels[i], expected[i]);
        }
    }
}
