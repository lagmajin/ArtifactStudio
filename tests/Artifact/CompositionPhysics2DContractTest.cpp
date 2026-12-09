#include <gtest/gtest.h>

#include <QCoreApplication>
#include <QJsonArray>
#include <QJsonObject>
#include <QTransform>
#include <QString>
#include <QVariant>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <memory>
#include <utility>
#include <vector>

import Artifact.Composition.Abstract;
import Artifact.Composition.InitParams;
import Artifact.Layer.Abstract;
import Artifact.Layer.Factory;
import Artifact.Layer.InitParams;
import Artifact.Layers.SolidImage;
import Color.Float;
import Frame.Range;
import Physics.System;
import Physics2D;
import Property.Abstract;
import Time.Rational;
import Undo.UndoManager;
import Utils.Id;
import Utils.String.UniString;

namespace {

class CoreApplication final : public testing::Environment {
public:
    void SetUp() override
    {
        if (QCoreApplication::instance()) return;
        static int argc = 1;
        static char applicationName[] = "ArtifactCompositionPhysics2DContractTest";
        static char* argv[] = {applicationName, nullptr};
        application_ = new QCoreApplication(argc, argv);
    }

    void TearDown() override
    {
        delete application_;
        application_ = nullptr;
    }

private:
    QCoreApplication* application_ = nullptr;
};

testing::Environment* const coreApplication =
    testing::AddGlobalTestEnvironment(new CoreApplication());

Artifact::ArtifactCompositionInitParams makeCompositionParams()
{
    Artifact::ArtifactCompositionInitParams params(
        ArtifactCore::UniString(QStringLiteral("Physics2DStartBoundary")),
        ArtifactCore::FloatColor(0.02f, 0.025f, 0.04f, 1.0f));
    params.setResolution(320, 180);
    params.setFrameRate(30.0);
    params.setDurationFrames(20);
    return params;
}

} // namespace

TEST(CompositionPhysics2DContractTest,
     CollisionAndJointEditsDoNotCreateBodiesBeforeSimulationStart)
{
    using namespace ArtifactCore;

    Artifact::ArtifactAbstractComposition composition(
        CompositionID(QStringLiteral("physics2d-start-boundary-contract")),
        makeCompositionParams());
    composition.setPhysics2DSimulationStartFrame(5);

    Artifact::ArtifactLayerFactory factory;
    Artifact::ArtifactSolidLayerInitParams layerParams(
        QStringLiteral("BoundaryBody"));
    layerParams.setWidth(48);
    layerParams.setHeight(32);
    const auto created = factory.createLayer(layerParams);
    ASSERT_TRUE(created.success);
    ASSERT_TRUE(created.layer);
    ASSERT_TRUE(composition.appendLayerTop(created.layer).success);

    const auto layer = created.layer;
    const QTransform authoredTransform = layer->getLocalTransformAt(0);
    ASSERT_TRUE(layer->setLayerPropertyValue(
        QStringLiteral("component.collision.enabled"), QVariant(true)));
    ASSERT_TRUE(layer->setLayerPropertyValue(
        QStringLiteral("component.joint.enabled"), QVariant(true)));

    auto& physics = PhysicsSystem::instance();
    composition.goToFrame(3);
    EXPECT_EQ(layer->getLocalTransform(), authoredTransform);
    EXPECT_EQ(layer->getLocalTransformAt(2), authoredTransform);
    auto world = physics.getCompositionRigidWorld(composition.id());
    EXPECT_TRUE(!world || !world->hasBodies());

    composition.goToFrame(4);
    EXPECT_EQ(layer->getLocalTransform(), authoredTransform);
    EXPECT_EQ(layer->getLocalTransformAt(4), authoredTransform);
    world = physics.getCompositionRigidWorld(composition.id());
    EXPECT_TRUE(!world || !world->hasBodies());

    composition.goToFrame(5);
    world = physics.getCompositionRigidWorld(composition.id());
    ASSERT_TRUE(world);
    EXPECT_TRUE(world->hasBodies());
    EXPECT_EQ(world->getBodies().size(), 1U);
}

TEST(CompositionPhysics2DContractTest,
     DynamicHandoffUsesPreviousAuthoredPoseAcrossNegativeFrames)
{
    using namespace ArtifactCore;

    Artifact::ArtifactAbstractComposition composition(
        CompositionID(QStringLiteral("physics2d-negative-handoff-contract")),
        makeCompositionParams());
    composition.setFrameRange(FrameRange(-3, 3));
    composition.setPhysics2DSimulationStartFrame(-3);

    Artifact::ArtifactLayerFactory factory;
    Artifact::ArtifactSolidLayerInitParams layerParams(
        QStringLiteral("NegativeHandoffBody"));
    layerParams.setWidth(48);
    layerParams.setHeight(32);
    const auto created = factory.createLayer(layerParams);
    ASSERT_TRUE(created.success);
    ASSERT_TRUE(created.layer);
    ASSERT_TRUE(composition.appendLayerTop(created.layer).success);
    const auto layer = created.layer;
    ASSERT_TRUE(layer->setLayerPropertyValue(
        QStringLiteral("component.collision.enabled"), QVariant(true)));

    const auto positionX = layer->getProperty(
        QStringLiteral("transform.position.x"));
    const auto rotation = layer->getProperty(
        QStringLiteral("transform.rotation"));
    const auto bodyType = layer->getProperty(
        QStringLiteral("component.collision.bodyType"));
    ASSERT_TRUE(positionX);
    ASSERT_TRUE(rotation);
    ASSERT_TRUE(bodyType);
    positionX->addKeyFrame(layer->keyframeTimeAtFrame(-3), QVariant(0.0),
                           InterpolationType::Linear);
    positionX->addKeyFrame(layer->keyframeTimeAtFrame(-2), QVariant(10.0),
                           InterpolationType::Linear);
    rotation->addKeyFrame(layer->keyframeTimeAtFrame(-3), QVariant(179.0),
                          InterpolationType::Linear);
    rotation->addKeyFrame(layer->keyframeTimeAtFrame(-2), QVariant(-179.0),
                          InterpolationType::Linear);
    bodyType->addKeyFrame(layer->keyframeTimeAtFrame(-3), QVariant(1),
                          InterpolationType::Constant);
    bodyType->addKeyFrame(layer->keyframeTimeAtFrame(-2), QVariant(0),
                          InterpolationType::Constant);

    composition.goToFrame(-3);
    auto world = PhysicsSystem::instance().getCompositionRigidWorld(
        composition.id());
    ASSERT_TRUE(world);
    auto bodies = world->getBodies();
    ASSERT_EQ(bodies.size(), 1U);
    ASSERT_TRUE(bodies[0]);
    EXPECT_EQ(bodies[0]->type(), RigidBody2D::Type::Static);

    composition.goToFrame(-2);
    world = PhysicsSystem::instance().getCompositionRigidWorld(
        composition.id());
    ASSERT_TRUE(world);
    bodies = world->getBodies();
    ASSERT_EQ(bodies.size(), 1U);
    ASSERT_TRUE(bodies[0]);
    EXPECT_EQ(bodies[0]->type(), RigidBody2D::Type::Dynamic);
    EXPECT_NEAR(bodies[0]->linearVelocity().x(), 300.0f, 1.0e-3f);
    EXPECT_NEAR(bodies[0]->linearVelocity().y(), 0.0f, 1.0e-3f);
    const float expectedAngularVelocity = static_cast<float>(
        30.0 * (2.0 * std::acos(-1.0) / 180.0));
    EXPECT_NEAR(bodies[0]->angularVelocity(), expectedAngularVelocity,
                1.0e-3f);
}

TEST(CompositionPhysics2DContractTest,
     CachedRewindAndReplayMatchesSequentialRigidSnapshots)
{
    using namespace ArtifactCore;

    Artifact::ArtifactAbstractComposition composition(
        CompositionID(QStringLiteral("physics2d-replay-contract")),
        makeCompositionParams());
    Artifact::ArtifactLayerFactory factory;
    Artifact::ArtifactSolidLayerInitParams layerParams(
        QStringLiteral("ReplayBody"));
    layerParams.setWidth(48);
    layerParams.setHeight(32);
    const auto created = factory.createLayer(layerParams);
    ASSERT_TRUE(created.success);
    ASSERT_TRUE(created.layer);
    ASSERT_TRUE(composition.appendLayerTop(created.layer).success);
    ASSERT_TRUE(created.layer->setLayerPropertyValue(
        QStringLiteral("component.collision.enabled"), QVariant(true)));

    composition.goToFrame(0);
    for (std::int64_t frame = 1; frame <= 8; ++frame) {
        composition.goToFrame(frame);
    }
    EXPECT_TRUE(composition.hasCompleteRigidBody2DBake(0, 8));
    EXPECT_FALSE(composition.hasCompleteRigidBody2DBake(-1, 8));
    EXPECT_FALSE(composition.hasCompleteRigidBody2DBake(0, 9));
    QJsonObject preBoundaryBake =
        composition.exportLayerComponentSimulationBake();
    QJsonArray invalidRigidFrames =
        preBoundaryBake.value(QStringLiteral("rigidFrames")).toArray();
    ASSERT_FALSE(invalidRigidFrames.isEmpty());
    QJsonObject invalidFrame = invalidRigidFrames.front().toObject();
    invalidFrame.insert(QStringLiteral("frame"), QStringLiteral("-1"));
    invalidRigidFrames[0] = invalidFrame;
    preBoundaryBake.insert(QStringLiteral("rigidFrames"), invalidRigidFrames);
    EXPECT_FALSE(composition.importLayerComponentSimulationBake(
        preBoundaryBake));
    EXPECT_TRUE(composition.hasCompleteRigidBody2DBake(0, 8));
    const QJsonArray sequentialSnapshots =
        composition.exportLayerComponentSimulationBake()
            .value(QStringLiteral("rigidFrames")).toArray();
    ASSERT_EQ(sequentialSnapshots.size(), 9);
    const QJsonArray firstBodies = sequentialSnapshots.front().toObject()
        .value(QStringLiteral("state")).toObject()
        .value(QStringLiteral("bodies")).toArray();
    const QJsonArray lastBodies = sequentialSnapshots.back().toObject()
        .value(QStringLiteral("state")).toObject()
        .value(QStringLiteral("bodies")).toArray();
    ASSERT_EQ(firstBodies.size(), 1);
    ASSERT_EQ(lastBodies.size(), 1);
    const QJsonArray firstPosition = firstBodies.front().toObject()
        .value(QStringLiteral("position")).toArray();
    const QJsonArray lastPosition = lastBodies.front().toObject()
        .value(QStringLiteral("position")).toArray();
    ASSERT_EQ(firstPosition.size(), 2);
    ASSERT_EQ(lastPosition.size(), 2);
    EXPECT_NE(firstPosition[1].toDouble(), lastPosition[1].toDouble());

    composition.goToFrame(3);
    composition.goToFrame(8);
    EXPECT_TRUE(composition.restoreRigidBody2DBakeFrame(4));
    const QJsonArray replayedSnapshots =
        composition.exportLayerComponentSimulationBake()
            .value(QStringLiteral("rigidFrames")).toArray();
    EXPECT_EQ(replayedSnapshots, sequentialSnapshots);
}

TEST(CompositionPhysics2DContractTest,
     SimulationStartFrameRoundTripsInsideNegativeCompositionRange)
{
    using namespace ArtifactCore;

    Artifact::ArtifactAbstractComposition composition(
        CompositionID(QStringLiteral("physics2d-start-frame-json-contract")),
        makeCompositionParams());
    composition.setFrameRange(FrameRange(-10, 20));
    composition.setPhysics2DSimulationStartFrame(-4);

    const auto restored =
        Artifact::ArtifactAbstractComposition::fromJson(composition.toJson());
    ASSERT_TRUE(restored);
    EXPECT_EQ(restored->frameRange().start().framePosition(), -10);
    EXPECT_EQ(restored->frameRange().end().framePosition(), 20);
    EXPECT_EQ(restored->physics2DSimulationStartFrame(), -4);
}

TEST(CompositionPhysics2DContractTest,
     PersistentSimulationBakeRejectsAChangedPhysicsStartBoundary)
{
    using namespace ArtifactCore;

    Artifact::ArtifactAbstractComposition composition(
        CompositionID(QStringLiteral("physics2d-sidecar-boundary-contract")),
        makeCompositionParams());
    Artifact::ArtifactLayerFactory factory;
    Artifact::ArtifactSolidLayerInitParams layerParams(
        QStringLiteral("PersistentBody"));
    layerParams.setWidth(48);
    layerParams.setHeight(32);
    const auto created = factory.createLayer(layerParams);
    ASSERT_TRUE(created.success);
    ASSERT_TRUE(created.layer);
    ASSERT_TRUE(composition.appendLayerTop(created.layer).success);
    ASSERT_TRUE(created.layer->setLayerPropertyValue(
        QStringLiteral("component.collision.enabled"), QVariant(true)));

    composition.goToFrame(0);
    composition.goToFrame(2);
    const QJsonObject savedBake =
        composition.exportLayerComponentSimulationBake();
    ASSERT_FALSE(savedBake.isEmpty());
    ASSERT_EQ(savedBake.value(QStringLiteral("physics2DSimulationStartFrame"))
                  .toInteger(), 0);
    ASSERT_TRUE(composition.importLayerComponentSimulationBake(savedBake));

    composition.setPhysics2DSimulationStartFrame(1);
    EXPECT_FALSE(composition.importLayerComponentSimulationBake(savedBake));
}

TEST(CompositionPhysics2DContractTest,
     BakeMacroReplacesOnlyTheRangeAndUndoRestoresTracksAndPhysicsFlags)
{
    using namespace ArtifactCore;

    Artifact::ArtifactAbstractComposition composition(
        CompositionID(QStringLiteral("physics2d-bake-undo-contract")),
        makeCompositionParams());
    Artifact::ArtifactLayerFactory factory;
    Artifact::ArtifactSolidLayerInitParams layerParams(
        QStringLiteral("BakeUndoBody"));
    layerParams.setWidth(48);
    layerParams.setHeight(32);
    const auto created = factory.createLayer(layerParams);
    ASSERT_TRUE(created.success);
    ASSERT_TRUE(created.layer);
    ASSERT_TRUE(composition.appendLayerTop(created.layer).success);
    const auto layer = created.layer;

    const auto outsideKey = [layer](const std::int64_t frame,
                                    const double value) {
        KeyFrame key;
        key.time = layer->keyframeTimeAtFrame(frame);
        key.value = value;
        key.interpolation = InterpolationType::Linear;
        return key;
    };
    ASSERT_TRUE(layer->getProperty(QStringLiteral("transform.position.x")));
    ASSERT_TRUE(layer->getProperty(QStringLiteral("transform.position.y")));
    ASSERT_TRUE(layer->getProperty(QStringLiteral("transform.rotation")));
    const auto seedTrack = [&outsideKey, &layer](const QString& path) {
        const auto property = layer->getProperty(path);
        if (!property) return std::vector<KeyFrame>{};
        const auto before = outsideKey(-1, 10.0);
        const auto after = outsideKey(4, 40.0);
        property->addKeyFrame(before.time, before.value, before.interpolation);
        property->addKeyFrame(after.time, after.value, after.interpolation);
        return property->getKeyFrames();
    };
    const std::pair<QString, std::vector<KeyFrame>> tracks[] = {
        {QStringLiteral("transform.position.x"),
         seedTrack(QStringLiteral("transform.position.x"))},
        {QStringLiteral("transform.position.y"),
         seedTrack(QStringLiteral("transform.position.y"))},
        {QStringLiteral("transform.rotation"),
         seedTrack(QStringLiteral("transform.rotation"))},
    };
    const auto expectKeyEqual = [](const KeyFrame& actual,
                                   const KeyFrame& expected) {
        EXPECT_EQ(actual.time, expected.time);
        EXPECT_EQ(actual.value, expected.value);
        EXPECT_EQ(actual.interpolation, expected.interpolation);
        EXPECT_FLOAT_EQ(actual.cp1_x, expected.cp1_x);
        EXPECT_FLOAT_EQ(actual.cp1_y, expected.cp1_y);
        EXPECT_FLOAT_EQ(actual.cp2_x, expected.cp2_x);
        EXPECT_FLOAT_EQ(actual.cp2_y, expected.cp2_y);
        EXPECT_EQ(actual.roving, expected.roving);
        EXPECT_EQ(actual.anchor, expected.anchor);
        EXPECT_EQ(actual.colorLabel, expected.colorLabel);
        EXPECT_EQ(actual.soft, expected.soft);
    };
    ASSERT_TRUE(layer->setLayerPropertyValue(
        QStringLiteral("component.collision.enabled"), QVariant(true)));
    ASSERT_TRUE(layer->setLayerPropertyValue(
        QStringLiteral("component.joint.enabled"), QVariant(true)));

    auto macro = std::make_unique<Artifact::MacroUndoCommand>(
        QStringLiteral("Bake 2D rigid transform contract"));
    const auto mergeRange = [&outsideKey](
        const std::vector<KeyFrame>& before, const std::int64_t frameOffset) {
        std::vector<KeyFrame> after;
        for (const auto& key : before) {
            if (key.time < outsideKey(1, 0.0).time ||
                outsideKey(3, 0.0).time < key.time) {
                after.push_back(key);
            }
        }
        for (std::int64_t frame = 1; frame <= 3; ++frame) {
            after.push_back(outsideKey(frame, frameOffset + frame));
        }
        std::sort(after.begin(), after.end(),
                  [](const KeyFrame& left, const KeyFrame& right) {
                      return left.time < right.time;
                  });
        return after;
    };
    for (const auto& [path, before] : tracks) {
        macro->addChild(std::make_unique<Artifact::SetLayerPropertyKeyframesCommand>(
            layer, path, before, mergeRange(before, 0),
            QStringLiteral("Bake 2D Rigid Body Transform")));
    }
    macro->addChild(std::make_unique<Artifact::SetLayerPropertyValueCommand>(
        layer, QStringLiteral("component.collision.enabled"), QVariant(true),
        QVariant(false), QStringLiteral("Disable Baked 2D Rigid Body")));
    macro->addChild(std::make_unique<Artifact::SetLayerPropertyValueCommand>(
        layer, QStringLiteral("component.joint.enabled"), QVariant(true),
        QVariant(false), QStringLiteral("Disable Baked 2D Rigid Body Joint")));

    Artifact::UndoManager manager;
    ASSERT_TRUE(manager.push(std::move(macro)));
    const auto propertyValue = [&layer](const QString& path) {
        const auto property = layer->getProperty(path);
        return property ? property->getValue() : QVariant{};
    };
    ASSERT_TRUE(propertyValue(QStringLiteral("component.collision.enabled"))
                    .isValid());
    ASSERT_TRUE(propertyValue(QStringLiteral("component.joint.enabled"))
                    .isValid());
    EXPECT_FALSE(propertyValue(
        QStringLiteral("component.collision.enabled")).toBool());
    EXPECT_FALSE(propertyValue(
        QStringLiteral("component.joint.enabled")).toBool());
    for (const auto& [path, before] : tracks) {
        const auto property = layer->getProperty(path);
        ASSERT_TRUE(property);
        const auto after = property->getKeyFrames();
        const auto expectedAfter = mergeRange(before, 0);
        ASSERT_EQ(after.size(), expectedAfter.size());
        for (std::size_t index = 0; index < expectedAfter.size(); ++index) {
            expectKeyEqual(after[index], expectedAfter[index]);
        }
    }

    manager.undo();
    EXPECT_TRUE(propertyValue(
        QStringLiteral("component.collision.enabled")).toBool());
    EXPECT_TRUE(propertyValue(
        QStringLiteral("component.joint.enabled")).toBool());
    for (const auto& [path, before] : tracks) {
        const auto property = layer->getProperty(path);
        ASSERT_TRUE(property);
        const auto restored = property->getKeyFrames();
        ASSERT_EQ(restored.size(), before.size());
        for (std::size_t index = 0; index < before.size(); ++index) {
            expectKeyEqual(restored[index], before[index]);
        }
    }

    manager.redo();
    EXPECT_FALSE(propertyValue(
        QStringLiteral("component.collision.enabled")).toBool());
    EXPECT_FALSE(propertyValue(
        QStringLiteral("component.joint.enabled")).toBool());
    for (const auto& [path, before] : tracks) {
        const auto property = layer->getProperty(path);
        ASSERT_TRUE(property);
        const auto redone = property->getKeyFrames();
        const auto expectedAfter = mergeRange(before, 0);
        ASSERT_EQ(redone.size(), expectedAfter.size());
        for (std::size_t index = 0; index < expectedAfter.size(); ++index) {
            expectKeyEqual(redone[index], expectedAfter[index]);
        }
    }
}
