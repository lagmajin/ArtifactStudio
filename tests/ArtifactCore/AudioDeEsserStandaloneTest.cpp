#include <gtest/gtest.h>

#include <QJsonObject>
#include <QVector>
#include <QtGlobal>

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <utility>

import Audio.Effect.Dynamics;
import Audio.Segment;
import Core.ArtifactString;

using namespace ArtifactCore;

namespace {
AudioSegment makeMono(int sampleRate, QVector<float> samples)
{
    AudioSegment segment;
    segment.sampleRate = sampleRate;
    segment.layout = AudioChannelLayout::Mono;
    segment.startFrame = 0;
    segment.channelData.push_back(std::move(samples));
    return segment;
}

AudioSegment makeStereo(int sampleRate, QVector<float> left, QVector<float> right)
{
    AudioSegment segment;
    segment.sampleRate = sampleRate;
    segment.layout = AudioChannelLayout::Stereo;
    segment.startFrame = 0;
    segment.channelData.push_back(std::move(left));
    segment.channelData.push_back(std::move(right));
    return segment;
}

QVector<float> makeSine(float freq, int sampleRate, int frames, float amp)
{
    QVector<float> data(frames);
    for (int i = 0; i < frames; ++i) {
        data[i] = amp * std::sin(2.0f * 3.14159265f * freq * i / sampleRate);
    }
    return data;
}
}

TEST(AudioDeEsserStandaloneTest, ExposesExpectedDefaults)
{
    const AudioDeEsser deesser;
    EXPECT_EQ(toStdString(deesser.getName()), "De-Esser");
    EXPECT_EQ(toStdString(deesser.effectType()), "de_esser");
    EXPECT_FLOAT_EQ(deesser.getFrequency(), 6500.0f);
    EXPECT_FLOAT_EQ(deesser.getThresholdDb(), -30.0f);
    EXPECT_FLOAT_EQ(deesser.getReduction(), 0.6f);
}

TEST(AudioDeEsserStandaloneTest, SettersClampAndRestoreDefaultsForNonFinite)
{
    AudioDeEsser deesser;
    deesser.setFrequency(99999.0f);
    deesser.setReduction(-1.0f);
    EXPECT_FLOAT_EQ(deesser.getFrequency(), 12000.0f);
    EXPECT_FLOAT_EQ(deesser.getReduction(), 0.0f);

    deesser.setFrequency(std::numeric_limits<float>::quiet_NaN());
    deesser.setThresholdDb(std::numeric_limits<float>::infinity());
    EXPECT_FLOAT_EQ(deesser.getFrequency(), 6500.0f);
    EXPECT_FLOAT_EQ(deesser.getThresholdDb(), -30.0f);
}

TEST(AudioDeEsserStandaloneTest, ZeroReductionLeavesSignalUnchanged)
{
    AudioDeEsser deesser;
    deesser.setReduction(0.0f);
    auto segment = makeMono(48000, makeSine(8000.0f, 48000, 64, 1.0f));
    const QVector<float> before = segment.channelData[0];

    deesser.process(segment);

    EXPECT_EQ(segment.channelData[0], before);
}

TEST(AudioDeEsserStandaloneTest, AttenuatesLoudHighFrequencyContent)
{
    AudioDeEsser deesser;
    deesser.setFrequency(6500.0f);
    deesser.setThresholdDb(-30.0f);
    deesser.setReduction(1.0f);
    auto segment = makeMono(48000, makeSine(8000.0f, 48000, 4800, 1.0f));
    const QVector<float> before = segment.channelData[0];

    deesser.process(segment);

    bool differs = false;
    for (qsizetype i = 0; i < before.size(); ++i) {
        EXPECT_TRUE(std::isfinite(segment.channelData[0][i]));
        differs = differs || (segment.channelData[0][i] != before[i]);
    }
    EXPECT_TRUE(differs);
}

TEST(AudioDeEsserStandaloneTest, PreservesLowFrequencyContentBelowCrossover)
{
    AudioDeEsser deesser;
    deesser.setFrequency(12000.0f);
    deesser.setThresholdDb(-30.0f);
    deesser.setReduction(1.0f);
    auto segment = makeMono(48000, makeSine(1000.0f, 48000, 4800, 0.5f));
    const QVector<float> before = segment.channelData[0];

    deesser.process(segment);

    ASSERT_EQ(segment.channelData[0].size(), before.size());
    for (qsizetype frame = 0; frame < before.size(); ++frame)
        EXPECT_NEAR(segment.channelData[0][frame], before[frame], 1e-5f) << frame;
}

TEST(AudioDeEsserStandaloneTest, KeepsFilterAndDetectorStateIndependentPerChannel)
{
    AudioDeEsser stereoProcessor;
    AudioDeEsser leftReference;
    AudioDeEsser rightReference;

    const QVector<float> leftBlockOne = makeSine(1000.0f, 48000, 2048, 0.4f);
    const QVector<float> rightBlockOne = makeSine(8000.0f, 48000, 2048, 1.0f);
    auto stereoOne = makeStereo(48000, leftBlockOne, rightBlockOne);
    auto leftOne = makeMono(48000, leftBlockOne);
    auto rightOne = makeMono(48000, rightBlockOne);
    stereoProcessor.process(stereoOne);
    leftReference.process(leftOne);
    rightReference.process(rightOne);

    EXPECT_EQ(stereoOne.channelData[0], leftOne.channelData[0]);
    EXPECT_EQ(stereoOne.channelData[1], rightOne.channelData[0]);

    const QVector<float> leftBlockTwo = makeSine(1000.0f, 48000, 2048, 0.2f);
    const QVector<float> rightBlockTwo = makeSine(8000.0f, 48000, 2048, 0.5f);
    auto stereoTwo = makeStereo(48000, leftBlockTwo, rightBlockTwo);
    auto leftTwo = makeMono(48000, leftBlockTwo);
    auto rightTwo = makeMono(48000, rightBlockTwo);
    stereoProcessor.process(stereoTwo);
    leftReference.process(leftTwo);
    rightReference.process(rightTwo);

    EXPECT_EQ(stereoTwo.channelData[0], leftTwo.channelData[0]);
    EXPECT_EQ(stereoTwo.channelData[1], rightTwo.channelData[0]);
}

TEST(AudioDeEsserStandaloneTest,
     DetectorAndFilterStateMatchAcrossIrregularBlockBoundaries)
{
    constexpr int sampleRate = 48000;
    constexpr int frameCount = 4097;
    QVector<float> input(frameCount);
    for (int frame = 0; frame < frameCount; ++frame) {
        const float highFrequencyLevel = (frame / 173) % 2 == 0
            ? 0.15f : 0.9f;
        const float low = 0.2f * std::sin(
            2.0f * 3.14159265f * 1000.0f * frame / sampleRate);
        const float high = highFrequencyLevel * std::sin(
            2.0f * 3.14159265f * 8000.0f * frame / sampleRate);
        input[frame] = low + high;
    }

    AudioDeEsser wholeProcessor;
    wholeProcessor.setFrequency(6500.0f);
    wholeProcessor.setThresholdDb(-30.0f);
    wholeProcessor.setReduction(0.85f);
    auto wholeBlock = makeMono(sampleRate, input);
    wholeProcessor.process(wholeBlock);

    AudioDeEsser segmentedProcessor;
    segmentedProcessor.setFrequency(6500.0f);
    segmentedProcessor.setThresholdDb(-30.0f);
    segmentedProcessor.setReduction(0.85f);
    constexpr std::array<int, 6> blockSizes{1, 31, 257, 7, 509, 64};
    QVector<float> segmentedOutput;
    segmentedOutput.reserve(input.size());
    int start = 0;
    std::size_t blockIndex = 0;
    while (start < frameCount) {
        const int count = std::min(blockSizes[blockIndex % blockSizes.size()],
                                   frameCount - start);
        auto block = makeMono(sampleRate, input.mid(start, count));
        block.startFrame = start;
        segmentedProcessor.process(block);
        segmentedOutput += block.channelData[0];
        start += count;
        ++blockIndex;
    }

    ASSERT_EQ(segmentedOutput.size(), wholeBlock.channelData[0].size());
    EXPECT_EQ(segmentedOutput, wholeBlock.channelData[0]);
}

TEST(AudioDeEsserStandaloneTest, BypassPreservesInputSamples)
{
    AudioDeEsser deesser;
    deesser.setBypass(true);
    auto segment = makeMono(48000, QVector<float>{0.25f, -0.5f, 0.75f});

    deesser.process(segment);

    EXPECT_EQ(segment.channelData[0], (QVector<float>{0.25f, -0.5f, 0.75f}));
}

TEST(AudioDeEsserStandaloneTest, NonFiniteInputSamplesAreReplacedWithSilence)
{
    AudioDeEsser deesser;
    const float nan = std::numeric_limits<float>::quiet_NaN();
    auto segment = makeMono(48000, QVector<float>{nan, nan, nan});

    deesser.process(segment);

    for (const float sample : segment.channelData[0])
        EXPECT_TRUE(std::isfinite(sample));
}

TEST(AudioDeEsserStandaloneTest, InvalidSampleRateLeavesInputUnchanged)
{
    AudioDeEsser deesser;
    auto segment = makeMono(0, QVector<float>{0.25f, -0.5f});

    deesser.process(segment);

    EXPECT_EQ(segment.channelData[0], (QVector<float>{0.25f, -0.5f}));
}

TEST(AudioDeEsserStandaloneTest, JsonRoundTripPreservesSettingsAndBypass)
{
    AudioDeEsser source;
    source.setFrequency(8000.0f);
    source.setThresholdDb(-20.0f);
    source.setReduction(0.8f);
    source.setBypass(true);

    AudioDeEsser restored;
    restored.fromJson(source.toJson());

    EXPECT_FLOAT_EQ(restored.getFrequency(), 8000.0f);
    EXPECT_FLOAT_EQ(restored.getThresholdDb(), -20.0f);
    EXPECT_FLOAT_EQ(restored.getReduction(), 0.8f);
    EXPECT_TRUE(restored.isBypassed());
}
