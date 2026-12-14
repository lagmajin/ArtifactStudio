#include <gtest/gtest.h>

#include <initializer_list>

#include <QCoreApplication>
#include <QJsonObject>
#include <QString>
#include <QVariant>
#include <QVector>

import Artifact.Composition.Abstract;
import Artifact.Composition.InitParams;
import Artifact.Layer.Abstract;
import Artifact.Layer.Factory;
import Artifact.Layer.InitParams;
import Artifact.Layers.SolidImage;
import Artifact.Timeline.KeyframeModel;
import Artifact.Timeline.TrackPainterView;
import Color.Float;
import Math.Interpolation.Types;
import Memory.SharedPtr;
import Property.Abstract;
import Property.Group;
import Time.Rational;
import Undo.UndoManager;
import Utils.Id;
import Utils.String.UniString;

using namespace Artifact;
using namespace ArtifactCore;

namespace {

PropertyGroup makeGroup(const QString& name,
                        std::initializer_list<QString> propertyPaths)
{
    PropertyGroup group(name);
    for (const auto& path : propertyPaths) {
        auto property = makeShared<AbstractProperty>();
        property->setName(path);
        group.addProperty(property);
    }
    return group;
}

} // namespace

TEST(ArtifactTimelinePropertyGroupContractTest,
     ShowsOnlyGroupsWhoseEveryPropertyUsesTextAnimatorPath)
{
    const auto valid = makeGroup(
        QStringLiteral("Animator Controls"),
        {QStringLiteral("text.animators.0.opacity"),
         QStringLiteral("text.animators.0.tracking.amount")});
    const auto matchingLabelOnly = makeGroup(
        QStringLiteral("Text Animator 1"),
        {QStringLiteral("components.cloner.amount")});
    const auto mixed = makeGroup(
        QStringLiteral("Animator Controls"),
        {QStringLiteral("text.animators.0.opacity"),
         QStringLiteral("transform.position.x")});
    const auto invalidIndex = makeGroup(
        QStringLiteral("Animator Controls"),
        {QStringLiteral("text.animators.first.opacity")});
    const auto empty = makeGroup(QStringLiteral("Animator Controls"), {});

    EXPECT_FALSE(ArtifactTimelineKeyframeModel::shouldHideTimelinePropertyGroup(valid));
    EXPECT_TRUE(
        ArtifactTimelineKeyframeModel::shouldHideTimelinePropertyGroup(matchingLabelOnly));
    EXPECT_TRUE(ArtifactTimelineKeyframeModel::shouldHideTimelinePropertyGroup(mixed));
    EXPECT_TRUE(
        ArtifactTimelineKeyframeModel::shouldHideTimelinePropertyGroup(invalidIndex));
    EXPECT_TRUE(ArtifactTimelineKeyframeModel::shouldHideTimelinePropertyGroup(empty));
}


TEST(ArtifactTimelineKeyframeContractTest,
     EaseInTargetsTheIncomingSegmentAndUndoRestoresItsHandles)
{
    int argc = 1;
    char name[] = "timeline-keyframe-contract";
    char* argv[] = {name, nullptr};
    QCoreApplication application(argc, argv);

    ArtifactCompositionInitParams params(
        UniString(QStringLiteral("Timeline keyframe contract")),
        FloatColor(0.0f, 0.0f, 0.0f, 1.0f));
    params.setResolution(64, 64);
    params.setFrameRate(30.0);
    params.setDurationFrames(30);
    auto composition = makeShared<ArtifactAbstractComposition>(
        CompositionID(QStringLiteral("timeline-ease-in")), params);

    ArtifactLayerFactory factory;
    ArtifactSolidLayerInitParams layerParams(QStringLiteral("Animated layer"));
    layerParams.setWidth(32);
    layerParams.setHeight(32);
    const auto created = factory.createLayer(layerParams);
    ASSERT_TRUE(created.success);
    ASSERT_TRUE(composition->appendLayerTop(created.layer).success);

    const auto path = QStringLiteral("transform.position.x");
    AbstractPropertyPtr position;
    for (const auto& group : created.layer->getLayerPropertyGroups()) {
        for (const auto& property : group.sortedProperties()) {
            if (property && property->getName() == path) {
                position = property;
            }
        }
    }
    ASSERT_TRUE(position);
    position->setAnimatable(true);
    position->addKeyFrame(RationalTime(0, 30), QVariant(0.0),
                          InterpolationType::Bezier, 0.2f, 0.4f, 0.7f, 0.6f);
    position->addKeyFrame(RationalTime(10, 30), QVariant(10.0),
                          InterpolationType::Linear);
    position->addKeyFrame(RationalTime(20, 30), QVariant(20.0),
                          InterpolationType::Linear);

    ArtifactTimelineTrackPainterView::KeyframeMarkerVisual middle;
    middle.layerId = created.layer->id();
    middle.propertyPath = path;
    middle.frame = 10.0;
    ASSERT_EQ(ArtifactTimelineTrackPainterView::applyEasyEase(
                  composition, {middle}, InterpolationType::EaseIn), 1);

    const auto eased = position->getKeyFrames();
    ASSERT_EQ(eased.size(), 3u);
    EXPECT_FLOAT_EQ(eased[0].cp1_x, 0.2f);
    EXPECT_FLOAT_EQ(eased[0].cp1_y, 0.4f);
    EXPECT_FLOAT_EQ(eased[0].cp2_x, 1.0f - 1.0f / 3.0f);
    EXPECT_FLOAT_EQ(eased[0].cp2_y, 1.0f);
    EXPECT_EQ(eased[1].interpolation, InterpolationType::Linear);

    UndoManager::instance()->undo();
    const auto restored = position->getKeyFrames();
    ASSERT_EQ(restored.size(), 3u);
    EXPECT_FLOAT_EQ(restored[0].cp2_x, 0.7f);
    EXPECT_FLOAT_EQ(restored[0].cp2_y, 0.6f);
}

TEST(ArtifactTimelineKeyframeContractTest,
     ClipboardTimeUsesSourceRateAndSupportsLegacyFrameRecords)
{
    const QJsonObject source{
        {QStringLiteral("frame"), 12},
        {QStringLiteral("timeValue"), 12},
        {QStringLiteral("timeScale"), 24}};
    const QJsonObject legacy{{QStringLiteral("frame"), 12}};

    EXPECT_EQ(ArtifactTimelineTrackPainterView::pasteRecordSourceTime(source, 60)
                  .rescaledTo(60),
              30);
    EXPECT_EQ(ArtifactTimelineTrackPainterView::pasteRecordSourceTime(legacy, 60)
                  .rescaledTo(60),
              12);
}

TEST(ArtifactTimelineKeyframeContractTest, NavigationUsesAdjacentKeysAndWraps)
{
    const QVector<qint64> frames{10, 20, 30};
    using Model = ArtifactTimelineKeyframeModel;

    EXPECT_EQ(Model::keyframeNavigationTarget(frames, 25, -1), 20);
    EXPECT_EQ(Model::keyframeNavigationTarget(frames, 25, 1), 30);
    EXPECT_EQ(Model::keyframeNavigationTarget(frames, 20, -1), 10);
    EXPECT_EQ(Model::keyframeNavigationTarget(frames, 20, 1), 30);
    EXPECT_EQ(Model::keyframeNavigationTarget(frames, 10, -1), 30);
    EXPECT_EQ(Model::keyframeNavigationTarget(frames, 30, 1), 10);
    EXPECT_EQ(Model::keyframeNavigationTarget(frames, 5, 2), 20);
    EXPECT_EQ(Model::keyframeNavigationTarget(frames, 25, -2), 10);
    EXPECT_EQ(Model::keyframeNavigationTarget(frames, 20, 0), -1);
    EXPECT_EQ(Model::keyframeNavigationTarget({}, 20, 1), -1);
}
