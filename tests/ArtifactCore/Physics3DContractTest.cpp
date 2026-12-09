#include <gtest/gtest.h>

#include <QVector3D>
#include <QString>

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
