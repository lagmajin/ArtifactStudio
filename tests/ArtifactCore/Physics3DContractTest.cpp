#include <gtest/gtest.h>

#include <QVector3D>
#include <QString>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

import Physics.System;
import Physics.RigidBody3D;
import Utils.Id;

using namespace ArtifactCore;

TEST(Physics3DContractTest, CompositionWorldStepsAndRestoresSnapshot)
{
    PhysicsSystem& system = PhysicsSystem::instance();
    const CompositionID compositionId(
        QStringLiteral("{00000000-0000-0000-0000-000000000341}"));
    const LayerID layerId(
        QStringLiteral("{00000000-0000-0000-0000-000000000342}"));
    system.unregisterCompositionRigidWorld3D(compositionId);

    struct Cleanup final {
        PhysicsSystem& system;
        CompositionID compositionId;
        PhysicsLODSettings previousLod;
        ~Cleanup()
        {
            system.unregisterCompositionRigidWorld3D(compositionId);
            system.setPhysicsLODSettings(previousLod);
        }
    } cleanup{system, compositionId, system.physicsLODSettings()};

    PhysicsLODSettings lod;
    lod.level = PhysicsLODLevel::Full;
    lod.rigidBodySubSteps = 2;
    system.setPhysicsLODSettings(lod);

    ASSERT_TRUE(system.addCompositionRigidBody3DBox(
        compositionId, layerId, QVector3D(0.0f, 4.0f, 0.0f),
        QVector3D(0.5f, 0.5f, 0.5f), QVector3D()));

    system.updateCompositionRigidWorld3D(compositionId, 1.0f / 60.0f);
    Physics3DBodyPose firstState;
    ASSERT_TRUE(system.compositionRigidBody3DState(
        compositionId, layerId, firstState));
    EXPECT_LT(firstState.positionMeters.y(), 4.0f);
    ASSERT_TRUE(system.captureCompositionRigidSnapshot(compositionId, 1));

    for (int step = 0; step < 12; ++step) {
        system.updateCompositionRigidWorld3D(compositionId, 1.0f / 60.0f);
    }
    Physics3DBodyPose advancedState;
    ASSERT_TRUE(system.compositionRigidBody3DState(
        compositionId, layerId, advancedState));
    EXPECT_LT(advancedState.positionMeters.y(), firstState.positionMeters.y());

    ASSERT_TRUE(system.restoreCompositionRigidSnapshot(compositionId, 1));
    Physics3DBodyPose restoredState;
    ASSERT_TRUE(system.compositionRigidBody3DState(
        compositionId, layerId, restoredState));
    EXPECT_NEAR(restoredState.positionMeters.y(),
                firstState.positionMeters.y(), 1.0e-5f);
    EXPECT_NEAR(restoredState.rotationDegrees.x(),
                firstState.rotationDegrees.x(), 1.0e-4f);
    EXPECT_NEAR(restoredState.rotationDegrees.y(),
                firstState.rotationDegrees.y(), 1.0e-4f);
    EXPECT_NEAR(restoredState.rotationDegrees.z(),
                firstState.rotationDegrees.z(), 1.0e-4f);

    for (int step = 0; step < 180; ++step) {
        system.updateCompositionRigidWorld3D(compositionId, 1.0f / 60.0f);
    }
    Physics3DBodyPose restingState;
    ASSERT_TRUE(system.compositionRigidBody3DState(
        compositionId, layerId, restingState));
    EXPECT_GE(restingState.positionMeters.y(), -0.55f);

}

TEST(Physics3DContractTest, WorldRejectsInvalidAndDuplicateBodies)
{
    Physics3DWorld world;
    const LayerID layerId(
        QStringLiteral("{00000000-0000-0000-0000-000000000343}"));

    EXPECT_FALSE(world.addDynamicSphere(
        layerId, QVector3D(), -1.0f, QVector3D()));
    ASSERT_TRUE(world.addDynamicBox(
        layerId, QVector3D(0.0f, 2.0f, 0.0f),
        QVector3D(0.5f, 0.5f, 0.5f), QVector3D()));
    EXPECT_FALSE(world.addDynamicBox(
        layerId, QVector3D(0.0f, 3.0f, 0.0f),
        QVector3D(0.5f, 0.5f, 0.5f), QVector3D()));
    EXPECT_EQ(world.bodyCount(), 1u);
    EXPECT_TRUE(world.hasBody(layerId));
}

TEST(Physics3DContractTest,
     LiveBodyDynamicsEditPreservesPoseAndVelocityAndRejectsInvalidValues)
{
    Physics3DWorld world;
    const LayerID layerId(
        QStringLiteral("{00000000-0000-0000-0000-000000000344}"));
    ASSERT_TRUE(world.addDynamicSphere(
        layerId, QVector3D(0.0f, 12.0f, 0.0f), 0.5f, QVector3D()));
    for (int step = 0; step < 12; ++step) {
        world.step(1.0f / 60.0f, 2);
    }

    Physics3DBodyState beforeEdit;
    ASSERT_TRUE(world.bodyState(layerId, beforeEdit));
    EXPECT_LT(beforeEdit.linearVelocityMetersPerSecond.y(), 0.0f);
    EXPECT_FALSE(world.setBodyDynamics(
        layerId, 0.5f, 0.1f, 0.1f, 1.0f, false));
    EXPECT_FALSE(world.setBodyDynamics(
        layerId, 1000.0f, 0.1f, 0.1f, 3.0f, true));

    Physics3DBodyState afterRejectedEdit;
    ASSERT_TRUE(world.bodyState(layerId, afterRejectedEdit));
    EXPECT_NEAR(afterRejectedEdit.positionMeters.y(),
                beforeEdit.positionMeters.y(), 1.0e-5f);
    EXPECT_NEAR(afterRejectedEdit.linearVelocityMetersPerSecond.y(),
                beforeEdit.linearVelocityMetersPerSecond.y(), 1.0e-5f);

    ASSERT_TRUE(world.setBodyDynamics(
        layerId, 1000.0f, 0.1f, 0.5f, 0.0f, true));
    Physics3DBodyState afterEdit;
    ASSERT_TRUE(world.bodyState(layerId, afterEdit));
    EXPECT_NEAR(afterEdit.positionMeters.x(), beforeEdit.positionMeters.x(),
                1.0e-5f);
    EXPECT_NEAR(afterEdit.positionMeters.y(), beforeEdit.positionMeters.y(),
                1.0e-5f);
    EXPECT_NEAR(afterEdit.positionMeters.z(), beforeEdit.positionMeters.z(),
                1.0e-5f);
    EXPECT_NEAR(afterEdit.linearVelocityMetersPerSecond.x(),
                beforeEdit.linearVelocityMetersPerSecond.x(), 1.0e-5f);
    EXPECT_NEAR(afterEdit.linearVelocityMetersPerSecond.y(),
                beforeEdit.linearVelocityMetersPerSecond.y(), 1.0e-5f);
    EXPECT_NEAR(afterEdit.angularVelocityRadiansPerSecond.y(),
                beforeEdit.angularVelocityRadiansPerSecond.y(), 1.0e-5f);
}

TEST(Physics3DContractTest,
     LiveBodyDynamicsEditInvalidatesFutureCompositionSnapshots)
{
    PhysicsSystem& system = PhysicsSystem::instance();
    const CompositionID compositionId(
        QStringLiteral("{00000000-0000-0000-0000-000000000345}"));
    const LayerID layerId(
        QStringLiteral("{00000000-0000-0000-0000-000000000346}"));
    system.unregisterCompositionRigidWorld3D(compositionId);
    struct Cleanup final {
        PhysicsSystem& system;
        CompositionID compositionId;
        ~Cleanup() { system.unregisterCompositionRigidWorld3D(compositionId); }
    } cleanup{system, compositionId};

    ASSERT_TRUE(system.addCompositionRigidBody3DSphere(
        compositionId, layerId, QVector3D(0.0f, 5.0f, 0.0f), 0.5f,
        QVector3D()));
    ASSERT_TRUE(system.captureCompositionRigidSnapshot(compositionId, 1));
    ASSERT_TRUE(system.setCompositionRigidBody3DDynamics(
        compositionId, layerId, 1000.0f, 0.1f, 0.5f, 0.0f, true));
    EXPECT_FALSE(system.restoreCompositionRigidSnapshot(compositionId, 1));
}

TEST(Physics3DContractTest,
     SnapshotRestoreRejectsMalformedStateWithoutPartialMutation)
{
    Physics3DWorld world;
    const LayerID firstLayerId(
        QStringLiteral("{00000000-0000-0000-0000-000000000351}"));
    const LayerID secondLayerId(
        QStringLiteral("{00000000-0000-0000-0000-000000000352}"));
    ASSERT_TRUE(world.addDynamicBox(
        firstLayerId, QVector3D(-2.0f, 4.0f, 0.0f),
        QVector3D(0.5f, 0.5f, 0.5f), QVector3D()));
    ASSERT_TRUE(world.addDynamicSphere(
        secondLayerId, QVector3D(2.0f, 6.0f, 0.0f), 0.5f, QVector3D()));

    const Physics3DSnapshot authoredState = world.snapshot();
    ASSERT_EQ(authoredState.bodies.size(), 2u);
    for (int step = 0; step < 18; ++step) {
        world.step(1.0f / 60.0f, 2);
    }
    const Physics3DSnapshot currentState = world.snapshot();
    ASSERT_EQ(currentState.bodies.size(), 2u);
    ASSERT_LT(currentState.bodies[0].positionMeters.y(),
              authoredState.bodies[0].positionMeters.y());

    Physics3DSnapshot duplicateBody = authoredState;
    duplicateBody.bodies[1].layerId = duplicateBody.bodies[0].layerId;
    EXPECT_FALSE(world.canRestoreSnapshot(duplicateBody));
    EXPECT_FALSE(world.restoreSnapshot(duplicateBody));

    Physics3DSnapshot invalidVelocity = authoredState;
    invalidVelocity.bodies[0].positionMeters = QVector3D(99.0f, 99.0f, 99.0f);
    invalidVelocity.bodies[1].linearVelocityMetersPerSecond.setY(
        std::numeric_limits<float>::quiet_NaN());
    EXPECT_FALSE(world.canRestoreSnapshot(invalidVelocity));
    EXPECT_FALSE(world.restoreSnapshot(invalidVelocity));

    const Physics3DSnapshot stateAfterRejectedRestore = world.snapshot();
    ASSERT_EQ(stateAfterRejectedRestore.bodies.size(), 2u);
    for (std::size_t index = 0; index < currentState.bodies.size(); ++index) {
        EXPECT_EQ(stateAfterRejectedRestore.bodies[index].layerId,
                  currentState.bodies[index].layerId);
        EXPECT_NEAR(stateAfterRejectedRestore.bodies[index].positionMeters.x(),
                    currentState.bodies[index].positionMeters.x(), 1.0e-5f);
        EXPECT_NEAR(stateAfterRejectedRestore.bodies[index].positionMeters.y(),
                    currentState.bodies[index].positionMeters.y(), 1.0e-5f);
        EXPECT_NEAR(stateAfterRejectedRestore.bodies[index]
                        .linearVelocityMetersPerSecond.y(),
                    currentState.bodies[index].linearVelocityMetersPerSecond.y(),
                    1.0e-5f);
    }
}

TEST(Physics3DContractTest,
     CompositionWorldResolvesBoxStackAndSphereFloorContacts)
{
    PhysicsSystem& system = PhysicsSystem::instance();
    const CompositionID compositionId(
        QStringLiteral("{00000000-0000-0000-0000-000000000361}"));
    const LayerID lowerBoxId(
        QStringLiteral("{00000000-0000-0000-0000-000000000362}"));
    const LayerID upperBoxId(
        QStringLiteral("{00000000-0000-0000-0000-000000000363}"));
    const LayerID sphereId(
        QStringLiteral("{00000000-0000-0000-0000-000000000364}"));
    system.unregisterCompositionRigidWorld3D(compositionId);

    struct Cleanup final {
        PhysicsSystem& system;
        CompositionID compositionId;
        PhysicsLODSettings previousLod;
        ~Cleanup()
        {
            system.unregisterCompositionRigidWorld3D(compositionId);
            system.setPhysicsLODSettings(previousLod);
        }
    } cleanup{system, compositionId, system.physicsLODSettings()};

    PhysicsLODSettings lod;
    lod.level = PhysicsLODLevel::Full;
    lod.rigidBodySubSteps = 4;
    system.setPhysicsLODSettings(lod);

    ASSERT_TRUE(system.addCompositionRigidBody3DBox(
        compositionId, lowerBoxId, QVector3D(0.0f, 3.0f, 0.0f),
        QVector3D(0.5f, 0.5f, 0.5f), QVector3D()));
    ASSERT_TRUE(system.addCompositionRigidBody3DBox(
        compositionId, upperBoxId, QVector3D(0.0f, 5.0f, 0.0f),
        QVector3D(0.5f, 0.5f, 0.5f), QVector3D()));
    ASSERT_TRUE(system.addCompositionRigidBody3DSphere(
        compositionId, sphereId, QVector3D(3.0f, 3.0f, 0.0f), 0.5f,
        QVector3D()));

    for (int step = 0; step < 360; ++step) {
        system.updateCompositionRigidWorld3D(compositionId, 1.0f / 60.0f);
    }

    Physics3DBodyPose lowerBox;
    Physics3DBodyPose upperBox;
    Physics3DBodyPose sphere;
    ASSERT_TRUE(system.compositionRigidBody3DState(
        compositionId, lowerBoxId, lowerBox));
    ASSERT_TRUE(system.compositionRigidBody3DState(
        compositionId, upperBoxId, upperBox));
    ASSERT_TRUE(system.compositionRigidBody3DState(
        compositionId, sphereId, sphere));
    EXPECT_NEAR(lowerBox.positionMeters.y(), -0.5f, 0.08f);
    EXPECT_NEAR(upperBox.positionMeters.y() - lowerBox.positionMeters.y(),
                1.0f, 0.10f);
    EXPECT_NEAR(sphere.positionMeters.y(), -0.5f, 0.08f);
}

TEST(Physics3DContractTest,
     MotionTypesDriveAuthoredBodiesAndSnapshotOnlyDynamicState)
{
    Physics3DWorld world;
    const LayerID dynamicId(
        QStringLiteral("{00000000-0000-0000-0000-000000000371}"));
    const LayerID kinematicId(
        QStringLiteral("{00000000-0000-0000-0000-000000000372}"));
    const LayerID staticId(
        QStringLiteral("{00000000-0000-0000-0000-000000000373}"));

    ASSERT_TRUE(world.addDynamicSphere(
        dynamicId, QVector3D(0.0f, -0.5f, 0.0f), 0.5f, QVector3D()));
    ASSERT_TRUE(world.addBox(
        kinematicId, QVector3D(-4.0f, -0.5f, 0.0f),
        QVector3D(0.25f, 0.25f, 0.25f), QVector3D(),
        Physics3DBodyMotionType::Kinematic));
    ASSERT_TRUE(world.addBox(
        staticId, QVector3D(4.0f, -0.5f, 0.0f),
        QVector3D(0.1f, 1.5f, 1.5f), QVector3D(),
        Physics3DBodyMotionType::Static));
    EXPECT_FALSE(world.addSphere(
        LayerID(QStringLiteral("{00000000-0000-0000-0000-000000000374}")),
        QVector3D(), 0.5f, QVector3D(),
        static_cast<Physics3DBodyMotionType>(99)));

    Physics3DBodyState dynamicState;
    Physics3DBodyState kinematicState;
    Physics3DBodyState staticState;
    ASSERT_TRUE(world.bodyState(dynamicId, dynamicState));
    ASSERT_TRUE(world.bodyState(kinematicId, kinematicState));
    ASSERT_TRUE(world.bodyState(staticId, staticState));
    EXPECT_EQ(dynamicState.motionType, Physics3DBodyMotionType::Dynamic);
    EXPECT_EQ(kinematicState.motionType, Physics3DBodyMotionType::Kinematic);
    EXPECT_EQ(staticState.motionType, Physics3DBodyMotionType::Static);
    EXPECT_FALSE(world.setBodyTransform(
        dynamicId, QVector3D(0.0f, 10.0f, 0.0f), QVector3D(), 1.0f / 60.0f));

    for (int step = 1; step <= 240; ++step) {
        const float targetX = std::min(-4.0f + 0.05f * step, 2.0f);
        ASSERT_TRUE(world.setBodyTransform(
            kinematicId, QVector3D(targetX, -0.5f, 0.0f), QVector3D(),
            1.0f / 60.0f));
        world.step(1.0f / 60.0f, 2);
    }

    ASSERT_TRUE(world.bodyState(dynamicId, dynamicState));
    ASSERT_TRUE(world.bodyState(kinematicId, kinematicState));
    ASSERT_TRUE(world.bodyState(staticId, staticState));
    EXPECT_NEAR(kinematicState.positionMeters.x(), 2.0f, 0.05f);
    EXPECT_NEAR(staticState.positionMeters.x(), 4.0f, 1.0e-5f);
    EXPECT_GT(dynamicState.positionMeters.x(), 1.0f);
    EXPECT_LT(dynamicState.positionMeters.x(), 3.6f);

    const Physics3DSnapshot snapshot = world.snapshot();
    ASSERT_EQ(snapshot.bodies.size(), 1u);
    EXPECT_EQ(snapshot.bodies[0].layerId, dynamicId);
    EXPECT_EQ(snapshot.bodies[0].motionType,
              Physics3DBodyMotionType::Dynamic);
    EXPECT_TRUE(world.canRestoreSnapshot(snapshot));

    EXPECT_TRUE(world.setBodyTransform(
        staticId, QVector3D(5.0f, -0.5f, 0.0f), QVector3D(), 0.0f));
    ASSERT_TRUE(world.bodyState(staticId, staticState));
    EXPECT_NEAR(staticState.positionMeters.x(), 5.0f, 1.0e-5f);
    EXPECT_TRUE(world.restoreSnapshot(snapshot));
}

TEST(Physics3DContractTest, WorldEnforcesCapacityAndBodyLifecycle)
{
    Physics3DWorld world;
    LayerID removedLayerId;
    LayerID lastLayerId;
    for (std::size_t index = 0; index < Physics3DWorld::kMaximumBodies;
         ++index) {
        const QString layerIdString = QStringLiteral(
            "{00000000-0000-0000-0000-%1}").arg(
                static_cast<qulonglong>(index + 1), 12, 16, QLatin1Char('0'));
        const LayerID layerId(layerIdString);
        ASSERT_TRUE(world.addDynamicSphere(
            layerId, QVector3D(static_cast<float>(index) * 3.0f, 5.0f, 0.0f),
            0.25f, QVector3D()))
            << "failed to add body " << index << " of "
            << Physics3DWorld::kMaximumBodies;
        if (index == 127) removedLayerId = layerId;
        lastLayerId = layerId;
    }
    EXPECT_EQ(world.bodyCount(), Physics3DWorld::kMaximumBodies);

    const LayerID overflowLayerId(
        QStringLiteral("{00000000-0000-0000-0000-000000000399}"));
    EXPECT_FALSE(world.addDynamicSphere(
        overflowLayerId, QVector3D(0.0f, 8.0f, 0.0f), 0.25f, QVector3D()));
    EXPECT_EQ(world.bodyCount(), Physics3DWorld::kMaximumBodies);

    EXPECT_TRUE(world.removeBody(removedLayerId));
    EXPECT_FALSE(world.hasBody(removedLayerId));
    EXPECT_EQ(world.bodyCount(), Physics3DWorld::kMaximumBodies - 1);
    EXPECT_FALSE(world.removeBody(removedLayerId));
    EXPECT_TRUE(world.addDynamicSphere(
        removedLayerId, QVector3D(0.0f, 8.0f, 0.0f), 0.25f, QVector3D()));
    EXPECT_EQ(world.bodyCount(), Physics3DWorld::kMaximumBodies);

    world.clear();
    EXPECT_FALSE(world.hasBodies());
    EXPECT_EQ(world.bodyCount(), 0u);
    EXPECT_FALSE(world.hasBody(lastLayerId));
}

TEST(Physics3DContractTest,
     MaterialUpdatesRejectInvalidValuesAndPreserveBodyMotion)
{
    Physics3DWorld world;
    const LayerID layerId(
        QStringLiteral("{00000000-0000-0000-0000-000000000381}"));
    const LayerID missingLayerId(
        QStringLiteral("{00000000-0000-0000-0000-000000000382}"));
    ASSERT_TRUE(world.addDynamicBox(
        layerId, QVector3D(0.0f, 3.0f, 0.0f),
        QVector3D(0.5f, 0.5f, 0.5f), QVector3D()));
    world.step(1.0f / 60.0f, 2);
    const Physics3DSnapshot before = world.snapshot();
    ASSERT_EQ(before.bodies.size(), 1u);

    EXPECT_FALSE(world.setBodyMaterial(missingLayerId, 0.5f, 0.5f));
    EXPECT_FALSE(world.setBodyMaterial(
        layerId, std::numeric_limits<float>::quiet_NaN(), 0.5f));
    EXPECT_FALSE(world.setBodyMaterial(
        layerId, 0.5f, std::numeric_limits<float>::infinity()));
    ASSERT_TRUE(world.setBodyMaterial(layerId, 0.25f, 0.8f));

    const Physics3DSnapshot after = world.snapshot();
    ASSERT_EQ(after.bodies.size(), 1u);
    EXPECT_EQ(after.bodies[0].layerId, before.bodies[0].layerId);
    EXPECT_EQ(after.bodies[0].positionMeters, before.bodies[0].positionMeters);
    EXPECT_EQ(after.bodies[0].rotationDegrees, before.bodies[0].rotationDegrees);
    EXPECT_EQ(after.bodies[0].linearVelocityMetersPerSecond,
              before.bodies[0].linearVelocityMetersPerSecond);
    EXPECT_EQ(after.bodies[0].angularVelocityRadiansPerSecond,
              before.bodies[0].angularVelocityRadiansPerSecond);
}

TEST(Physics3DContractTest,
     CollisionCategoryMasksFilterPairsAndPublishContactTransitions)
{
    Physics3DWorld world;
    const LayerID staticId(
        QStringLiteral("{00000000-0000-0000-0000-0000000003A1}"));
    const LayerID dynamicId(
        QStringLiteral("{00000000-0000-0000-0000-0000000003A2}"));
    ASSERT_TRUE(world.addBox(
        staticId, QVector3D(0.0f, 0.0f, 0.0f),
        QVector3D(0.5f, 0.5f, 0.5f), QVector3D(),
        Physics3DBodyMotionType::Static, 1.0f, 0.7f, 0.0f, false,
        0.0f, 0.02f, 1.0f, 2, std::uint16_t{1} << 1, false));
    ASSERT_TRUE(world.addSphere(
        dynamicId, QVector3D(0.0f, 3.0f, 0.0f), 0.5f, QVector3D(),
        Physics3DBodyMotionType::Dynamic, 1.0f, 0.7f, 0.0f, false,
        0.0f, 0.02f, 1.0f, 1, std::uint16_t{1} << 2, false));

    Physics3DContactSnapshot contacts;
    bool sawStart = false;
    bool sawPersist = false;
    for (int step = 0; step < 120; ++step) {
        world.step(1.0f / 60.0f, 2);
        world.copyContactSnapshot(contacts);
        EXPECT_FALSE(contacts.overflowed);
        for (const auto& event : contacts.events) {
            if (event.sensor || event.worldSurface) continue;
            if (!((event.bodyA == staticId && event.bodyB == dynamicId) ||
                  (event.bodyA == dynamicId && event.bodyB == staticId))) {
                continue;
            }
            sawStart |= event.phase == Physics3DContactPhase::Start;
            sawPersist |= event.phase == Physics3DContactPhase::Persist;
            EXPECT_TRUE(std::isfinite(event.relativeSpeedMetersPerSecond));
        }
    }
    EXPECT_TRUE(sawStart);
    EXPECT_TRUE(sawPersist);

    Physics3DBodyState state;
    ASSERT_TRUE(world.bodyState(dynamicId, state));
    EXPECT_NEAR(state.positionMeters.y(), 1.0f, 0.08f);
    EXPECT_FALSE(world.setBodyCollision(dynamicId, 16, 0xFFFF, false));
    EXPECT_FALSE(world.setBodyCollision(
        LayerID(QStringLiteral("{00000000-0000-0000-0000-0000000003AF}")),
        1, 0xFFFF, false));
    ASSERT_TRUE(world.setBodyCollision(dynamicId, 1, 0, false));
    bool sawEnd = false;
    std::size_t transitionEventCount = 0;
    for (int step = 0; step < 6 && !sawEnd; ++step) {
        world.step(1.0f / 60.0f, 2);
        world.copyContactSnapshot(contacts);
        transitionEventCount += contacts.events.size();
        for (const auto& event : contacts.events) {
            if (((event.bodyA == staticId && event.bodyB == dynamicId) ||
                 (event.bodyA == dynamicId && event.bodyB == staticId)) &&
                event.phase == Physics3DContactPhase::End) {
                sawEnd = true;
            }
        }
    }
    EXPECT_TRUE(sawEnd) << "transition events observed: "
                        << transitionEventCount;

    for (int step = 0; step < 90; ++step) world.step(1.0f / 60.0f, 2);
    ASSERT_TRUE(world.bodyState(dynamicId, state));
    EXPECT_LT(state.positionMeters.y(), -1.0f);
}

TEST(Physics3DContractTest,
     SensorContactsReportStartPersistEndWithoutBlockingMotion)
{
    Physics3DWorld world;
    const LayerID sensorId(
        QStringLiteral("{00000000-0000-0000-0000-0000000003B1}"));
    const LayerID dynamicId(
        QStringLiteral("{00000000-0000-0000-0000-0000000003B2}"));
    ASSERT_TRUE(world.addBox(
        sensorId, QVector3D(0.0f, 2.0f, 0.0f),
        QVector3D(0.5f, 0.5f, 0.5f), QVector3D(),
        Physics3DBodyMotionType::Static, 1.0f, 0.7f, 0.0f, false,
        0.0f, 0.02f, 1.0f, 3, 0xFFFF, true));
    ASSERT_TRUE(world.addDynamicSphere(
        dynamicId, QVector3D(0.0f, 4.0f, 0.0f), 0.5f, QVector3D(),
        1.0f, 0.7f, 0.0f, false, 0.0f, 0.02f, 1.0f,
        4, 0xFFFF, false));

    Physics3DContactSnapshot contacts;
    bool sawStart = false;
    bool sawPersist = false;
    bool sawEnd = false;
    for (int step = 0; step < 150; ++step) {
        world.step(1.0f / 60.0f, 2);
        world.copyContactSnapshot(contacts);
        EXPECT_FALSE(contacts.overflowed);
        for (const auto& event : contacts.events) {
            if (!event.sensor || event.worldSurface ||
                !((event.bodyA == sensorId && event.bodyB == dynamicId) ||
                  (event.bodyA == dynamicId && event.bodyB == sensorId))) {
                continue;
            }
            sawStart |= event.phase == Physics3DContactPhase::Start;
            sawPersist |= event.phase == Physics3DContactPhase::Persist;
            sawEnd |= event.phase == Physics3DContactPhase::End;
        }
    }
    EXPECT_TRUE(sawStart);
    EXPECT_TRUE(sawPersist);
    EXPECT_TRUE(sawEnd);

    Physics3DBodyState state;
    ASSERT_TRUE(world.bodyState(dynamicId, state));
    EXPECT_LT(state.positionMeters.y(), -0.4f);
}

TEST(Physics3DContractTest, RemovingBodyPublishesContactEnd)
{
    Physics3DWorld world;
    const LayerID sensorId(
        QStringLiteral("{00000000-0000-0000-0000-0000000003C1}"));
    const LayerID dynamicId(
        QStringLiteral("{00000000-0000-0000-0000-0000000003C2}"));
    ASSERT_TRUE(world.addBox(
        sensorId, QVector3D(), QVector3D(1.0f, 1.0f, 1.0f), QVector3D(),
        Physics3DBodyMotionType::Static, 1.0f, 0.7f, 0.0f, false,
        0.0f, 0.02f, 1.0f, 3, 0xFFFF, true));
    ASSERT_TRUE(world.addDynamicSphere(
        dynamicId, QVector3D(0.0f, 0.25f, 0.0f), 0.5f, QVector3D(),
        1.0f, 0.7f, 0.0f, false, 0.0f, 0.02f, 1.0f,
        4, 0xFFFF, false));
    world.step(1.0f / 60.0f, 2);
    Physics3DContactSnapshot contacts;
    world.copyContactSnapshot(contacts);
    ASSERT_FALSE(contacts.events.isEmpty());
    ASSERT_TRUE(world.removeBody(dynamicId));
    world.copyContactSnapshot(contacts);
    bool sawEnd = false;
    for (const auto& event : contacts.events) {
        if (event.sensor && event.phase == Physics3DContactPhase::End &&
            ((event.bodyA == sensorId && event.bodyB == dynamicId) ||
             (event.bodyA == dynamicId && event.bodyB == sensorId))) {
            sawEnd = true;
        }
    }
    EXPECT_TRUE(sawEnd);
}
