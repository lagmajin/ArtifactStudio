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
#include <iterator>
#include <limits>
#include <memory>
#include <utility>
#include <vector>

import Artifact.Composition.Abstract;
import Artifact.Composition.InitParams;
import Artifact.Layer.Abstract;
import Artifact.Layer.Factory;
import Artifact.Layer.InitParams;
import Artifact.Layers.SolidImage;
import Audio.Segment;
import Color.Float;
import Frame.Position;
import Frame.Range;
import Math.Interpolation.Types;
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
    static_cast<void>(layer->getComponentPropertyGroups());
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
     CachedRewindAndReplayMatchesMultiBodyContactsAndRigidSnapshots)
{
    using namespace ArtifactCore;

    Artifact::ArtifactAbstractComposition composition(
        CompositionID(QStringLiteral("physics2d-replay-contract")),
        makeCompositionParams());
    Artifact::ArtifactLayerFactory factory;
    Artifact::ArtifactSolidLayerInitParams floorParams(
        QStringLiteral("ReplayFloor"));
    floorParams.setWidth(240);
    floorParams.setHeight(20);
    const auto floor = factory.createLayer(floorParams);
    ASSERT_TRUE(floor.success);
    ASSERT_TRUE(floor.layer);
    ASSERT_TRUE(composition.appendLayerTop(floor.layer).success);

    Artifact::ArtifactSolidLayerInitParams lowerParams(
        QStringLiteral("ReplayLowerBody"));
    lowerParams.setWidth(40);
    lowerParams.setHeight(32);
    const auto lower = factory.createLayer(lowerParams);
    ASSERT_TRUE(lower.success);
    ASSERT_TRUE(lower.layer);
    ASSERT_TRUE(composition.appendLayerTop(lower.layer).success);

    Artifact::ArtifactSolidLayerInitParams upperParams(
        QStringLiteral("ReplayUpperBody"));
    upperParams.setWidth(40);
    upperParams.setHeight(32);
    const auto upper = factory.createLayer(upperParams);
    ASSERT_TRUE(upper.success);
    ASSERT_TRUE(upper.layer);
    ASSERT_TRUE(composition.appendLayerTop(upper.layer).success);

    const auto configureBody = [](const auto& layer, const double x,
                                  const double y, const int bodyType) {
        return layer->setLayerPropertyValue(
                   QStringLiteral("transform.position.x"), QVariant(x)) &&
            layer->setLayerPropertyValue(
                   QStringLiteral("transform.position.y"), QVariant(y)) &&
            layer->setLayerPropertyValue(
                   QStringLiteral("component.collision.bodyType"),
                   QVariant(bodyType)) &&
            layer->setLayerPropertyValue(
                   QStringLiteral("component.collision.enabled"),
                   QVariant(true));
    };
    ASSERT_TRUE(configureBody(floor.layer, 160.0, 165.0, 1));
    ASSERT_TRUE(configureBody(lower.layer, 160.0, 100.0, 0));
    ASSERT_TRUE(configureBody(upper.layer, 160.0, 60.0, 0));

    composition.goToFrame(12);
    const QJsonArray directForwardSnapshots =
        composition.exportLayerComponentSimulationBake()
            .value(QStringLiteral("rigidFrames")).toArray();
    ASSERT_EQ(directForwardSnapshots.size(), 13);
    composition.goToFrame(0);
    for (std::int64_t frame = 1; frame <= 12; ++frame) {
        composition.goToFrame(frame);
    }
    EXPECT_TRUE(composition.hasCompleteRigidBody2DBake(0, 12));
    EXPECT_FALSE(composition.hasCompleteRigidBody2DBake(-1, 8));
    EXPECT_FALSE(composition.hasCompleteRigidBody2DBake(0, 13));
    QJsonObject preBoundaryBake =
        composition.exportLayerComponentSimulationBake();
    QJsonArray invalidRigidFrames =
        preBoundaryBake.value(QStringLiteral("rigidFrames")).toArray();
    ASSERT_FALSE(invalidRigidFrames.isEmpty());
    QJsonObject invalidFrame = invalidRigidFrames.at(0).toObject();
    invalidFrame.insert(QStringLiteral("frame"), QStringLiteral("-1"));
    invalidRigidFrames[0] = invalidFrame;
    preBoundaryBake.insert(QStringLiteral("rigidFrames"), invalidRigidFrames);
    EXPECT_FALSE(composition.importLayerComponentSimulationBake(
        preBoundaryBake));
    EXPECT_TRUE(composition.hasCompleteRigidBody2DBake(0, 12));
    const QJsonArray sequentialSnapshots =
        composition.exportLayerComponentSimulationBake()
            .value(QStringLiteral("rigidFrames")).toArray();
    ASSERT_EQ(sequentialSnapshots.size(), 13);
    EXPECT_EQ(sequentialSnapshots, directForwardSnapshots);
    const QJsonArray firstBodies = sequentialSnapshots.at(0).toObject()
        .value(QStringLiteral("state")).toObject()
        .value(QStringLiteral("bodies")).toArray();
    const QJsonObject lastFrame =
        sequentialSnapshots.at(sequentialSnapshots.size() - 1).toObject();
    const QJsonArray lastBodies = lastFrame
        .value(QStringLiteral("state")).toObject()
        .value(QStringLiteral("bodies")).toArray();
    ASSERT_EQ(firstBodies.size(), 3);
    ASSERT_EQ(lastBodies.size(), 3);
    bool anyBodyMoved = false;
    for (qsizetype bodyIndex = 0; bodyIndex < firstBodies.size(); ++bodyIndex) {
        const QJsonArray firstPosition = firstBodies[bodyIndex].toObject()
            .value(QStringLiteral("position")).toArray();
        const QJsonArray lastPosition = lastBodies[bodyIndex].toObject()
            .value(QStringLiteral("position")).toArray();
        ASSERT_EQ(firstPosition.size(), 2);
        ASSERT_EQ(lastPosition.size(), 2);
        anyBodyMoved = anyBodyMoved ||
            firstPosition != lastPosition;
    }
    EXPECT_TRUE(anyBodyMoved);
    bool contactCountOk = false;
    const qulonglong contactEventCount = lastFrame
        .value(QStringLiteral("contactEventCount")).toString()
        .toULongLong(&contactCountOk);
    ASSERT_TRUE(contactCountOk);
    EXPECT_GT(contactEventCount, 0U);

    auto& physics = PhysicsSystem::instance();
    auto world = physics.getCompositionRigidWorld(composition.id());
    ASSERT_TRUE(world);
    const Physics2DSnapshot sequentialLiveState = world->snapshot();
    ASSERT_EQ(sequentialLiveState.bodies.size(), 3U);

    composition.goToFrame(4);
    composition.goToFrame(12);
    const QJsonArray replayedSnapshots =
        composition.exportLayerComponentSimulationBake()
            .value(QStringLiteral("rigidFrames")).toArray();
    EXPECT_EQ(replayedSnapshots, sequentialSnapshots);
    world = physics.getCompositionRigidWorld(composition.id());
    ASSERT_TRUE(world);
    const Physics2DSnapshot replayedLiveState = world->snapshot();
    ASSERT_EQ(replayedLiveState.bodies.size(),
              sequentialLiveState.bodies.size());
    EXPECT_EQ(replayedLiveState.gravity, sequentialLiveState.gravity);
    for (std::size_t bodyIndex = 0;
         bodyIndex < sequentialLiveState.bodies.size(); ++bodyIndex) {
        const auto& expected = sequentialLiveState.bodies[bodyIndex];
        const auto& actual = replayedLiveState.bodies[bodyIndex];
        EXPECT_EQ(actual.bodyIndex, expected.bodyIndex);
        EXPECT_EQ(actual.ownerLayerId, expected.ownerLayerId);
        EXPECT_EQ(actual.cloneIndex, expected.cloneIndex);
        EXPECT_NEAR(actual.position.x(), expected.position.x(), 1.0e-5f);
        EXPECT_NEAR(actual.position.y(), expected.position.y(), 1.0e-5f);
        EXPECT_NEAR(actual.angle, expected.angle, 1.0e-5f);
        EXPECT_NEAR(actual.linearVelocity.x(),
                    expected.linearVelocity.x(), 1.0e-5f);
        EXPECT_NEAR(actual.linearVelocity.y(),
                    expected.linearVelocity.y(), 1.0e-5f);
        EXPECT_NEAR(actual.angularVelocity, expected.angularVelocity,
                    1.0e-5f);
        EXPECT_EQ(actual.type, expected.type);
        EXPECT_EQ(actual.awake, expected.awake);
    }
    EXPECT_TRUE(composition.restoreRigidBody2DBakeFrame(6));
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
    EXPECT_EQ(restored->frameRange().start(), -10);
    EXPECT_EQ(restored->frameRange().end(), 20);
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
     PersistentSimulationBakeRejectsMalformedJointAnchorsWithoutChangingCache)
{
    using namespace ArtifactCore;

    Artifact::ArtifactAbstractComposition composition(
        CompositionID(QStringLiteral("physics2d-sidecar-anchor-contract")),
        makeCompositionParams());
    Artifact::ArtifactLayerFactory factory;
    Artifact::ArtifactSolidLayerInitParams layerParams(
        QStringLiteral("AnchorOwner"));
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
    ASSERT_TRUE(composition.hasCompleteRigidBody2DBake(0, 2));
    const QJsonObject savedBake = composition.exportLayerComponentSimulationBake();
    const QString rigidFramesKey = QStringLiteral("rigidFrames");
    const QString anchorsKey = QStringLiteral("jointAnchors");
    const QString ownerId = created.layer->id().toString();
    const QJsonArray rigidFrames = savedBake.value(rigidFramesKey).toArray();
    ASSERT_EQ(rigidFrames.size(), 3);
    QJsonObject frame = rigidFrames.at(2).toObject();
    const QJsonArray validPoints{1.0, 2.0, 3.0, 4.0};
    // Seed a valid serialized joint entry to exercise the sidecar parser
    // independently of joint solver behavior.
    frame.insert(QStringLiteral("jointSignatures"),
                 QJsonObject{{ownerId, QStringLiteral("anchor-contract")}});
    const auto bakeWithAnchors = [&](const QJsonValue& anchors) {
        QJsonObject updatedFrame = frame;
        updatedFrame.insert(anchorsKey, anchors);
        QJsonArray updatedFrames = rigidFrames;
        updatedFrames[2] = updatedFrame;
        QJsonObject updatedBake = savedBake;
        updatedBake.insert(rigidFramesKey, updatedFrames);
        return updatedBake;
    };

    const QJsonObject validAnchors{{ownerId, validPoints}};
    ASSERT_TRUE(composition.importLayerComponentSimulationBake(
        bakeWithAnchors(validAnchors)));
    const QJsonObject acceptedBake = composition.exportLayerComponentSimulationBake();
    ASSERT_EQ(acceptedBake.value(rigidFramesKey).toArray().at(2).toObject()
                  .value(anchorsKey).toObject(), validAnchors);

    const double outOfRange =
        static_cast<double>(std::numeric_limits<float>::max()) * 2.0;
    const QJsonValue malformedAnchors[] = {
        QJsonArray{},
        QJsonObject{{ownerId, QJsonObject{}}},
        QJsonObject{{ownerId, QJsonArray{1.0, 2.0, 3.0}}},
        QJsonObject{{ownerId, QJsonArray{1.0, QStringLiteral("2"), 3.0, 4.0}}},
        QJsonObject{{ownerId, QJsonArray{1.0, 2.0, 3.0, -outOfRange}}},
        QJsonObject{{ownerId, validPoints},
                    {ownerId + QLatin1Char(' '), validPoints}},
    };
    for (std::size_t index = 0; index < std::size(malformedAnchors); ++index) {
        SCOPED_TRACE(index);
        EXPECT_FALSE(composition.importLayerComponentSimulationBake(
            bakeWithAnchors(malformedAnchors[index])));
        EXPECT_TRUE(composition.hasCompleteRigidBody2DBake(0, 2));
        EXPECT_EQ(composition.exportLayerComponentSimulationBake(), acceptedBake);
    }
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

TEST(CompositionPhysics2DContractTest,
     FallingBallCollisionProducesAcousticImpactAudio)
{
    using namespace ArtifactCore;

    // A 2D rigid-body contact must trigger AcousticSystem::OnCollision in
    // the composition, and the resulting modal impact must be audible
    // through Composition::getAudio().
    Artifact::ArtifactCompositionInitParams params(
        ArtifactCore::UniString(QStringLiteral("Physics2DAcousticBallDrop")),
        ArtifactCore::FloatColor(0.02f, 0.025f, 0.04f, 1.0f));
    params.setResolution(320, 180);
    params.setFrameRate(30.0);
    params.setDurationFrames(90);

    Artifact::ArtifactAbstractComposition composition(
        CompositionID(QStringLiteral("physics2d-acoustic-ball-drop")),
        params);

    Artifact::ArtifactLayerFactory factory;
    const auto createSolid = [&factory, &composition](
                                 const QString& name, const int width,
                                 const int height) {
        Artifact::ArtifactSolidLayerInitParams layerParams(name);
        layerParams.setWidth(width);
        layerParams.setHeight(height);
        const auto created = factory.createLayer(layerParams);
        EXPECT_TRUE(created.success);
        if (!created.success || !composition.appendLayerTop(created.layer).success) {
            return Artifact::ArtifactAbstractLayerPtr{};
        }
        return created.layer;
    };

    const auto floorLayer = createSolid(QStringLiteral("BallDropFloor"), 240, 20);
    const auto ballLayer = createSolid(QStringLiteral("FallingBall"), 32, 32);
    ASSERT_TRUE(floorLayer);
    ASSERT_TRUE(ballLayer);
    static_cast<void>(floorLayer->getComponentPropertyGroups());
    static_cast<void>(ballLayer->getComponentPropertyGroups());

    const auto configureBody = [](const auto& layer, const double x,
                                  const double y, const int bodyType,
                                  const int shape) {
        return layer->setLayerPropertyValue(
                   QStringLiteral("transform.position.x"), QVariant(x)) &&
            layer->setLayerPropertyValue(
                   QStringLiteral("transform.position.y"), QVariant(y)) &&
            layer->setLayerPropertyValue(
                   QStringLiteral("component.collision.bodyType"),
                   QVariant(bodyType)) &&
            layer->setLayerPropertyValue(
                   QStringLiteral("component.collision.shape"),
                   QVariant(shape)) &&
            layer->setLayerPropertyValue(
                   QStringLiteral("component.collision.enabled"),
                   QVariant(true));
    };
    // bodyType: 0 = Dynamic, 1 = Static. shape: 1 = Rectangle, 2 = Circle.
    ASSERT_TRUE(configureBody(floorLayer, 160.0, 165.0, 1, 1));
    ASSERT_TRUE(configureBody(ballLayer, 160.0, 40.0, 0, 2));

    struct AudioStats {
        double peak = 0.0;
        double rms = 0.0;
        bool finite = true;
        int channels = 0;
        int frames = 0;
    };
    const auto measureAudio = [](const AudioSegment& segment) {
        AudioStats stats;
        stats.channels = segment.channelCount();
        stats.frames = segment.frameCount();
        double squaredSum = 0.0;
        std::size_t sampleCount = 0;
        for (const auto& channel : segment.channelData) {
            for (const float sample : channel) {
                if (!std::isfinite(sample)) {
                    stats.finite = false;
                    continue;
                }
                stats.peak = std::max(stats.peak,
                                      static_cast<double>(std::abs(sample)));
                squaredSum += static_cast<double>(sample) * sample;
                ++sampleCount;
            }
        }
        if (sampleCount > 0) {
            stats.rms = std::sqrt(squaredSum / static_cast<double>(sampleCount));
        }
        return stats;
    };

    constexpr int kSampleRate = 48000;
    constexpr int kAudioFrames = 4800;
    constexpr int64_t kMaxFrame = 60;

    composition.goToFrame(0);
    const double startY = ballLayer->getLocalTransform().dy();

    // Negative control: no contact has happened yet, so the physical-audio
    // path must be silent even though getAudio() reports a produced segment.
    AudioSegment preImpact;
    ASSERT_TRUE(composition.getAudio(preImpact, FramePosition(0),
                                     kAudioFrames, kSampleRate));
    const AudioStats preStats = measureAudio(preImpact);
    EXPECT_TRUE(preStats.finite);
    EXPECT_GE(preStats.channels, 2);
    EXPECT_EQ(preStats.frames, kAudioFrames);
    EXPECT_LT(preStats.peak, 1.0e-6)
        << "audio before the first collision must be silent";

    int64_t firstLoudFrame = -1;
    double firstLoudRms = 0.0;
    double maxPeak = 0.0;
    bool allFinite = true;
    for (int64_t frame = 1; frame <= kMaxFrame; ++frame) {
        composition.goToFrame(frame);
        AudioSegment segment;
        ASSERT_TRUE(composition.getAudio(segment, FramePosition(frame),
                                         kAudioFrames, kSampleRate));
        const AudioStats stats = measureAudio(segment);
        allFinite = allFinite && stats.finite;
        maxPeak = std::max(maxPeak, stats.peak);
        if (firstLoudFrame < 0 && stats.peak > 0.01) {
            firstLoudFrame = frame;
            firstLoudRms = stats.rms;
        }
        // Two frames past the first audible impact is enough evidence that
        // the modal resonator keeps sounding while physics steps decay it.
        if (firstLoudFrame >= 0 && frame >= firstLoudFrame + 2) {
            break;
        }
    }

    EXPECT_TRUE(allFinite);
    EXPECT_GE(firstLoudFrame, 1)
        << "falling ball never produced an audible collision";
    EXPECT_LE(firstLoudFrame, kMaxFrame);
    EXPECT_GT(maxPeak, 0.01);
    EXPECT_GT(firstLoudRms, 0.001);
    EXPECT_GT(ballLayer->getLocalTransform().dy(), startY + 20.0)
        << "ball must actually have fallen to the floor";

    // The physics side must independently agree that a contact happened.
    const QJsonArray rigidFrames =
        composition.exportLayerComponentSimulationBake()
            .value(QStringLiteral("rigidFrames")).toArray();
    ASSERT_FALSE(rigidFrames.isEmpty());
    bool contactCountOk = false;
    const qulonglong contactEventCount = rigidFrames
        .at(rigidFrames.size() - 1).toObject()
        .value(QStringLiteral("contactEventCount")).toString()
        .toULongLong(&contactCountOk);
    ASSERT_TRUE(contactCountOk);
    EXPECT_GT(contactEventCount, 0U);
}
