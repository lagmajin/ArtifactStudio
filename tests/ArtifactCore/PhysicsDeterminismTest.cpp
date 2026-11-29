#include <gtest/gtest.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <span>
#include <QVector2D>
#include <box2d/box2d.h>

import Physics2D;
import Utils.Id;
import Physics.SoftBody;
import Physics.Fluid;
import Physics.Mpm2D;
import Physics.SandSim2D;
import Core.Simulation.Pyro;
import Container.NamedVector;

using namespace ArtifactCore;

namespace {

void expectSameSoftBodyState(const SoftBodySnapshot& a, const SoftBodySnapshot& b)
{
    ASSERT_EQ(a.points.size(), b.points.size());
    for (std::size_t i = 0; i < a.points.size(); ++i) {
        EXPECT_EQ(a.points[i].x, b.points[i].x);
        EXPECT_EQ(a.points[i].y, b.points[i].y);
        EXPECT_EQ(a.points[i].prevX, b.points[i].prevX);
        EXPECT_EQ(a.points[i].prevY, b.points[i].prevY);
    }
    ASSERT_EQ(a.constraints.size(), b.constraints.size());
}

void buildSameCloth(SoftBodySolver& solver)
{
    solver.buildGrid(0.0f, 0.0f, 100.0f, 80.0f, 8, 6);
}

void configureLiquidSolver(LiquidSolver2D& solver)
{
    solver.setGravity(0.15f, 1.8f);
    solver.setViscosity(0.12f);
    solver.setSurfaceTension(0.25f);
    solver.setSubsteps(3);
    solver.setSolverIterations(4);
}

void expectSameLiquidState(const LiquidSnapshot2D& a,
                           const LiquidSnapshot2D& b)
{
    ASSERT_EQ(a.particles.size(), b.particles.size());
    for (std::size_t i = 0; i < a.particles.size(); ++i) {
        EXPECT_EQ(a.particles[i].x, b.particles[i].x);
        EXPECT_EQ(a.particles[i].y, b.particles[i].y);
        EXPECT_EQ(a.particles[i].vx, b.particles[i].vx);
        EXPECT_EQ(a.particles[i].vy, b.particles[i].vy);
        EXPECT_EQ(a.particles[i].collisionImpact,
                  b.particles[i].collisionImpact);
    }
}

void expectSameMpmSnapshot(const MpmSnapshot2D& actual,
                           const MpmSnapshot2D& expected)
{
    EXPECT_EQ(actual.gridOrigin.x, expected.gridOrigin.x);
    EXPECT_EQ(actual.gridOrigin.y, expected.gridOrigin.y);
    EXPECT_EQ(actual.accumulatedTime, expected.accumulatedTime);
    EXPECT_EQ(actual.particleGridColumns, expected.particleGridColumns);
    EXPECT_EQ(actual.particleGridRows, expected.particleGridRows);
    EXPECT_EQ(actual.physicsWorldAccumulator, expected.physicsWorldAccumulator);
    EXPECT_EQ(actual.solverGridCellSize, expected.solverGridCellSize);
    EXPECT_EQ(actual.solverGridColumns, expected.solverGridColumns);
    EXPECT_EQ(actual.solverGridRows, expected.solverGridRows);
    EXPECT_EQ(actual.gridExpansionLimitReached, expected.gridExpansionLimitReached);
    EXPECT_EQ(actual.fracturedIndices, expected.fracturedIndices);
    ASSERT_EQ(actual.particles.size(), expected.particles.size());
    for (std::size_t index = 0; index < actual.particles.size(); ++index) {
        const auto& lhs = actual.particles[index];
        const auto& rhs = expected.particles[index];
        EXPECT_EQ(lhs.pos.x, rhs.pos.x);
        EXPECT_EQ(lhs.pos.y, rhs.pos.y);
        EXPECT_EQ(lhs.vel.x, rhs.vel.x);
        EXPECT_EQ(lhs.vel.y, rhs.vel.y);
        EXPECT_EQ(lhs.mass, rhs.mass);
        EXPECT_EQ(lhs.volume0, rhs.volume0);
        EXPECT_EQ(lhs.F.m00, rhs.F.m00);
        EXPECT_EQ(lhs.F.m01, rhs.F.m01);
        EXPECT_EQ(lhs.F.m10, rhs.F.m10);
        EXPECT_EQ(lhs.F.m11, rhs.F.m11);
        EXPECT_EQ(lhs.Fp.m00, rhs.Fp.m00);
        EXPECT_EQ(lhs.Fp.m01, rhs.Fp.m01);
        EXPECT_EQ(lhs.Fp.m10, rhs.Fp.m10);
        EXPECT_EQ(lhs.Fp.m11, rhs.Fp.m11);
        EXPECT_EQ(lhs.C.m00, rhs.C.m00);
        EXPECT_EQ(lhs.C.m01, rhs.C.m01);
        EXPECT_EQ(lhs.C.m10, rhs.C.m10);
        EXPECT_EQ(lhs.C.m11, rhs.C.m11);
        EXPECT_EQ(lhs.plasticStrain, rhs.plasticStrain);
        EXPECT_EQ(lhs.active, rhs.active);
        EXPECT_EQ(lhs.r, rhs.r);
        EXPECT_EQ(lhs.g, rhs.g);
        EXPECT_EQ(lhs.b, rhs.b);
    }
}

void configureMpmReplaySolver(MpmSolver2D& solver)
{
    EXPECT_TRUE(solver.setGrid(1.0f, 16, 16));
    solver.setMaterial(12000.0f, 0.2f);
    solver.setGravity(0.0f, 9.8f);
    solver.addParticlesGrid(8.0f, 7.0f, 2.0f, 2.0f, 3, 3, 1000.0f);
}

void expectSameSurfaceSnapshot(const LiquidSurfaceSnapshot2D& a,
                               const LiquidSurfaceSnapshot2D& b)
{
    ASSERT_EQ(a.triangles.size(), b.triangles.size());
    for (std::size_t i = 0; i < a.triangles.size(); ++i) {
        EXPECT_EQ(a.triangles[i].a.x, b.triangles[i].a.x);
        EXPECT_EQ(a.triangles[i].a.y, b.triangles[i].a.y);
        EXPECT_EQ(a.triangles[i].b.x, b.triangles[i].b.x);
        EXPECT_EQ(a.triangles[i].b.y, b.triangles[i].b.y);
        EXPECT_EQ(a.triangles[i].c.x, b.triangles[i].c.x);
        EXPECT_EQ(a.triangles[i].c.y, b.triangles[i].c.y);
        EXPECT_EQ(a.triangles[i].thickness, b.triangles[i].thickness);
        EXPECT_EQ(a.triangles[i].coverageA, b.triangles[i].coverageA);
        EXPECT_EQ(a.triangles[i].coverageB, b.triangles[i].coverageB);
        EXPECT_EQ(a.triangles[i].coverageC, b.triangles[i].coverageC);
    }
    ASSERT_EQ(a.contourSegments.size(), b.contourSegments.size());
    for (std::size_t i = 0; i < a.contourSegments.size(); ++i) {
        EXPECT_EQ(a.contourSegments[i].a.x, b.contourSegments[i].a.x);
        EXPECT_EQ(a.contourSegments[i].a.y, b.contourSegments[i].a.y);
        EXPECT_EQ(a.contourSegments[i].b.x, b.contourSegments[i].b.x);
        EXPECT_EQ(a.contourSegments[i].b.y, b.contourSegments[i].b.y);
    }
    ASSERT_EQ(a.foamPoints.size(), b.foamPoints.size());
    for (std::size_t i = 0; i < a.foamPoints.size(); ++i) {
        EXPECT_EQ(a.foamPoints[i].position.x, b.foamPoints[i].position.x);
        EXPECT_EQ(a.foamPoints[i].position.y, b.foamPoints[i].position.y);
        EXPECT_EQ(a.foamPoints[i].size, b.foamPoints[i].size);
        EXPECT_EQ(a.foamPoints[i].alpha, b.foamPoints[i].alpha);
        EXPECT_EQ(a.foamPoints[i].vx, b.foamPoints[i].vx);
        EXPECT_EQ(a.foamPoints[i].vy, b.foamPoints[i].vy);
    }
}

}

TEST(SoftBodyDeterminismTest, IdenticalInputsProduceIdenticalStates)
{
    SoftBodySolver a;
    SoftBodySolver b;
    buildSameCloth(a);
    buildSameCloth(b);

    for (int step = 0; step < 60; ++step) {
        a.update(1.0f / 30.0f, 0.0f, 900.0f);
        b.update(1.0f / 30.0f, 0.0f, 900.0f);
    }

    expectSameSoftBodyState(a.snapshot(), b.snapshot());
}

TEST(SoftBodyDeterminismTest, LodConstraintIterationsSurviveUpdate)
{
    // Regression: PhysicsSystem applies LOD constraint iterations via
    // setConstraintIterations(), then calls update() without an iteration
    // count. update() must keep the configured value instead of resetting
    // it, so both paths below must stay bit-identical.
    SoftBodySolver configured;
    SoftBodySolver explicitIterations;
    buildSameCloth(configured);
    buildSameCloth(explicitIterations);
    configured.setConstraintIterations(16);

    for (int step = 0; step < 30; ++step) {
        configured.update(1.0f / 30.0f, 0.0f, 900.0f);
        explicitIterations.update(1.0f / 30.0f, 0.0f, 900.0f, 16);
    }

    expectSameSoftBodyState(configured.snapshot(), explicitIterations.snapshot());
}

TEST(SoftBodyDeterminismTest, DefaultIterationsStayAtFive)
{
    SoftBodySolver implicitDefault;
    SoftBodySolver explicitDefault;
    buildSameCloth(implicitDefault);
    buildSameCloth(explicitDefault);

    for (int step = 0; step < 30; ++step) {
        implicitDefault.update(1.0f / 30.0f, 0.0f, 900.0f);
        explicitDefault.update(1.0f / 30.0f, 0.0f, 900.0f, 5);
    }

    expectSameSoftBodyState(implicitDefault.snapshot(), explicitDefault.snapshot());
}

TEST(SoftBodyFallTest, AuthoredGravityDrivesUnpinnedPoints)
{
    SoftBodySolver solver;
    solver.addPoint(0.0f, 0.0f);
    solver.setGravity(0.0f, 980.0f);

    // Use the configured-force overload: PhysicsSystem must not replace this
    // per-layer gravity with its legacy global default.
    solver.update(1.0f / 30.0f);

    EXPECT_GT(solver.point(0).y, 0.0f);
}

TEST(SoftBodyFallTest, AirDragReducesFreeFallVelocity)
{
    SoftBodySnapshot moving;
    moving.points.push_back({0.0f, 0.0f, 0.0f, -60.0f, 1.0f, false});

    SoftBodySolver withoutDrag;
    SoftBodySolver withDrag;
    ASSERT_TRUE(withoutDrag.restoreSnapshot(moving));
    ASSERT_TRUE(withDrag.restoreSnapshot(moving));
    withoutDrag.setGravity(0.0f, 0.0f);
    withDrag.setGravity(0.0f, 0.0f);
    withDrag.setLinearDamping(12.0f);

    withoutDrag.update(1.0f / 60.0f);
    withDrag.update(1.0f / 60.0f);

    EXPECT_LT(withDrag.point(0).y, withoutDrag.point(0).y);
}

TEST(SoftBodySnapshotTest, RejectsOutOfRangeConstraintWithoutMutatingState)
{
    SoftBodySolver solver;
    solver.addPoint(2.0f, 3.0f, 1.0f, true);
    const SoftBodySnapshot before = solver.snapshot();

    SoftBodySnapshot invalid = before;
    invalid.points[0].x = 99.0f;
    invalid.constraints.push_back({0, 1, 1.0f, 1.0f});

    EXPECT_FALSE(solver.canRestoreSnapshot(invalid));
    EXPECT_FALSE(solver.restoreSnapshot(invalid));
    const SoftBodySnapshot after = solver.snapshot();
    ASSERT_EQ(after.points.size(), before.points.size());
    EXPECT_FLOAT_EQ(after.points[0].x, before.points[0].x);
    EXPECT_FLOAT_EQ(after.points[0].y, before.points[0].y);
    EXPECT_TRUE(after.points[0].isPinned);
    EXPECT_TRUE(after.constraints.empty());
}

TEST(SoftBodySnapshotTest, RejectsInvalidGridShapeWithoutMutatingState)
{
    SoftBodySolver solver;
    solver.addPoint(2.0f, 3.0f, 1.0f, true);
    const SoftBodySnapshot before = solver.snapshot();

    SoftBodySnapshot negativeDimension = before;
    negativeDimension.gridColumns = -1;
    EXPECT_FALSE(solver.canRestoreSnapshot(negativeDimension));
    EXPECT_FALSE(solver.restoreSnapshot(negativeDimension));

    SoftBodySnapshot mismatchedPointCount = before;
    mismatchedPointCount.gridColumns = 2;
    mismatchedPointCount.gridRows = 2;
    EXPECT_FALSE(solver.canRestoreSnapshot(mismatchedPointCount));
    EXPECT_FALSE(solver.restoreSnapshot(mismatchedPointCount));

    const SoftBodySnapshot after = solver.snapshot();
    ASSERT_EQ(after.points.size(), before.points.size());
    EXPECT_FLOAT_EQ(after.points[0].x, before.points[0].x);
    EXPECT_FLOAT_EQ(after.points[0].y, before.points[0].y);
    EXPECT_TRUE(after.points[0].isPinned);
    EXPECT_EQ(after.gridColumns, before.gridColumns);
    EXPECT_EQ(after.gridRows, before.gridRows);
}

TEST(SoftBodySnapshotTest,
     RejectsInvalidVolumeTrianglesWithoutMutatingState)
{
    const float notANumber = std::numeric_limits<float>::quiet_NaN();
    const std::array invalidTriangles{
        SoftBodyVolumeTriangle{-1, 0, 1, 1.0f},
        SoftBodyVolumeTriangle{0, 1, 4, 1.0f},
        SoftBodyVolumeTriangle{0, 1, 2, notANumber},
    };

    for (const auto& invalidTriangle : invalidTriangles) {
        SoftBodySolver solver;
        solver.buildGrid(0.0f, 0.0f, 2.0f, 2.0f, 2, 2);
        solver.setPressureStiffness(0.5f);
        const SoftBodySnapshot before = solver.snapshot();

        SoftBodySnapshot invalid = before;
        invalid.volumeTriangles.push_back(invalidTriangle);

        EXPECT_FALSE(solver.canRestoreSnapshot(invalid));
        EXPECT_FALSE(solver.restoreSnapshot(invalid));

        const SoftBodySnapshot after = solver.snapshot();
        ASSERT_EQ(after.points.size(), before.points.size());
        for (std::size_t index = 0; index < before.points.size(); ++index) {
            EXPECT_FLOAT_EQ(after.points[index].x, before.points[index].x);
            EXPECT_FLOAT_EQ(after.points[index].y, before.points[index].y);
            EXPECT_FLOAT_EQ(after.points[index].prevX, before.points[index].prevX);
            EXPECT_FLOAT_EQ(after.points[index].prevY, before.points[index].prevY);
        }
        EXPECT_EQ(after.constraints.size(), before.constraints.size());
        EXPECT_TRUE(after.volumeTriangles.empty());
        EXPECT_EQ(after.gridColumns, before.gridColumns);
        EXPECT_EQ(after.gridRows, before.gridRows);
    }
}

TEST(SoftBodySnapshotTest, RestoresGridAndWindStateAndClampsAccumulatedTime)
{
    SoftBodySolver source;
    source.buildGrid(1.0f, 2.0f, 6.0f, 8.0f, 3, 2);
    SoftBodySnapshot checkpoint = source.snapshot();
    checkpoint.wind.directionX = -0.25f;
    checkpoint.wind.directionY = 0.75f;
    checkpoint.turbulenceTime = 2.5f;
    checkpoint.accumulatedTime = 1.0f;

    SoftBodySolver restored;
    restored.setFixedTimeStep(0.02f);
    restored.setMaxSubsteps(3);
    ASSERT_TRUE(restored.canRestoreSnapshot(checkpoint));
    ASSERT_TRUE(restored.restoreSnapshot(checkpoint));

    const SoftBodySnapshot result = restored.snapshot();
    EXPECT_EQ(result.gridColumns, checkpoint.gridColumns);
    EXPECT_EQ(result.gridRows, checkpoint.gridRows);
    EXPECT_EQ(result.points.size(), checkpoint.points.size());
    EXPECT_EQ(result.constraints.size(), checkpoint.constraints.size());
    EXPECT_FLOAT_EQ(result.wind.directionX, checkpoint.wind.directionX);
    EXPECT_FLOAT_EQ(result.wind.directionY, checkpoint.wind.directionY);
    EXPECT_FLOAT_EQ(result.turbulenceTime, checkpoint.turbulenceTime);
    EXPECT_FLOAT_EQ(result.accumulatedTime, 0.06f);
}

TEST(FluidDeterminismTest, IdenticalInputsProduceIdenticalDensity)
{
    FluidSolver2D a(32, 32);
    FluidSolver2D b(32, 32);

    for (int step = 0; step < 30; ++step) {
        for (auto* solver : { &a, &b }) {
            solver->addDensity(8, 8, 1.0f);
            solver->addVelocity(8, 8, 0.5f, -0.25f);
            solver->update(1.0f / 30.0f);
        }
    }

    for (int y = 0; y < 32; ++y) {
        for (int x = 0; x < 32; ++x) {
            EXPECT_EQ(a.getDensity(x, y), b.getDensity(x, y));
        }
    }
}

TEST(FluidDeterminismTest, ScalarFieldViewsExposeSolverStorageWithoutSnapshots)
{
    FluidSolver2D solver(12, 10);
    solver.addDensity(4, 6, 0.75f);
    solver.addTemperature(4, 6, 1.25f);

    const auto* density = solver.densityFieldData();
    const auto* temperature = solver.temperatureFieldData();
    ASSERT_NE(density, nullptr);
    ASSERT_NE(temperature, nullptr);
    EXPECT_EQ(solver.fieldElementCount(), 120u);
    EXPECT_FLOAT_EQ(density[6 * solver.width() + 4],
                    solver.getDensity(4, 6));
    EXPECT_FLOAT_EQ(temperature[6 * solver.width() + 4],
                    solver.getTemperature(4, 6));
}

TEST(PyroEffectProfileTest, ProvidesDistinctSmokeFireExplosionSteamAndFogDefaults)
{
    constexpr PyroResolution resolution{32, 48, 32};
    const auto smoke = makePyroEffectProfile(PyroEffectKind::Smoke, resolution);
    const auto fire = makePyroEffectProfile(PyroEffectKind::Fire, resolution);
    const auto explosion = makePyroEffectProfile(
        PyroEffectKind::Explosion, resolution);
    const auto steam = makePyroEffectProfile(PyroEffectKind::Steam, resolution);
    const auto fog = makePyroEffectProfile(PyroEffectKind::Fog, resolution);

    EXPECT_FLOAT_EQ(smoke.source.fuel, 0.0f);
    EXPECT_GT(smoke.source.temperature, fog.source.temperature);
    EXPECT_GT(fire.source.fuel, 0.0f);
    EXPECT_GT(explosion.source.temperature, fire.source.temperature);
    EXPECT_FLOAT_EQ(explosion.simulation.vorticity, 0.35f);
    EXPECT_GT(explosion.source.radialVelocity, 0.0f);
    EXPECT_LT(explosion.sourceDurationSeconds, smoke.sourceDurationSeconds);
    EXPECT_GT(steam.simulation.buoyancy, smoke.simulation.buoyancy);
    EXPECT_GT(fog.source.extent.x, smoke.source.extent.x);
    EXPECT_FLOAT_EQ(fog.source.temperature, 0.0f);
    EXPECT_FLOAT_EQ(fog.source.fuel, 0.0f);

    const PyroEffectProfile profiles[]{smoke, fire, explosion, steam, fog};
    for (const auto& profile : profiles) {
        EXPECT_TRUE(std::isfinite(profile.source.density));
        EXPECT_TRUE(std::isfinite(profile.source.temperature));
        EXPECT_TRUE(std::isfinite(profile.source.fuel));
        EXPECT_GT(profile.sourceDurationSeconds, 0.0f);
        EXPECT_GE(profile.source.extent.x, 0.0f);
        EXPECT_GE(profile.source.extent.y, 0.0f);
        EXPECT_GE(profile.source.extent.z, 0.0f);
    }
}

TEST(PyroEffectProfileTest, ScalesEmitterMotionToTheRequestedGridResolution)
{
    const auto small = makePyroEffectProfile(
        PyroEffectKind::Smoke, PyroResolution{16, 24, 16});
    const auto large = makePyroEffectProfile(
        PyroEffectKind::Smoke, PyroResolution{32, 48, 32});
    const auto smallExplosion = makePyroEffectProfile(
        PyroEffectKind::Explosion, PyroResolution{16, 24, 16});
    const auto largeExplosion = makePyroEffectProfile(
        PyroEffectKind::Explosion, PyroResolution{32, 48, 32});

    EXPECT_FLOAT_EQ(large.source.velocity.y,
                    2.0f * small.source.velocity.y);
    EXPECT_FLOAT_EQ(largeExplosion.source.radialVelocity,
                    2.0f * smallExplosion.source.radialVelocity);
}

TEST(PyroSourceTest, RadialExpansionSurvivesPressureProjectionDeterministically)
{
    PyroDomain domain{};
    domain.min = {-1.0f, -1.0f, -1.0f};
    domain.max = {1.0f, 1.0f, 1.0f};
    domain.voxelSize = 0.1f;
    domain.fixedTimeStep = 1.0f / 60.0f;

    const auto simulate = [&domain](const float radialVelocity) {
        PyroSimulation simulation(domain);
        PyroSimulationSettings settings{};
        settings.sourceDensity = 0.5f;
        settings.sourceTemperature = 0.0f;
        settings.sourceFuel = 0.0f;
        settings.dissipation = 0.0f;
        settings.coolingRate = 0.0f;
        settings.buoyancy = 0.0f;
        settings.vorticity = 0.0f;
        settings.pressureIterations = 20.0f;
        simulation.setSettings(settings);

        PyroSourceState source{};
        source.position = {};
        source.extent = {0.45f, 0.45f, 0.45f};
        source.density = 0.5f;
        source.radialVelocity = radialVelocity;
        const std::array sources{source};
        simulation.setSources(sources);
        simulation.step(1.0 / 60.0);

        const auto velocity = simulation.fields().velocityView().at(12, 9, 9);
        const float radialProjection =
            (velocity.x * 0.25f - velocity.y * 0.05f - velocity.z * 0.05f) /
            std::sqrt(0.25f * 0.25f + 0.05f * 0.05f + 0.05f * 0.05f);
        float maximumDivergence = 0.0f;
        for (const float value : simulation.fields().divergenceStorage()) {
            maximumDivergence = std::max(maximumDivergence, value);
        }
        return std::array{radialProjection, maximumDivergence};
    };

    const auto noExpansion = simulate(0.0f);
    const auto expansion = simulate(3.0f);
    const auto repeatedExpansion = simulate(3.0f);
    EXPECT_NEAR(noExpansion[0], 0.0f, 1.0e-6f);
    EXPECT_GT(expansion[0], 0.02f);
    EXPECT_GT(expansion[1], 0.0f);
    EXPECT_EQ(expansion, repeatedExpansion);
}

TEST(PyroTurbulenceTest, SmokeCurlOctavesAreBoundedDistinctAndDeterministic)
{
    PyroDomain domain{};
    domain.min = {-0.8f, -0.8f, -0.8f};
    domain.max = {0.8f, 0.8f, 0.8f};
    domain.voxelSize = 0.1f;
    domain.fixedTimeStep = 1.0 / 60.0;

    const auto simulate = [&domain](const std::uint8_t octaves) {
        PyroSimulation simulation(domain);
        simulation.setCacheInterval(0);
        PyroSimulationSettings settings{};
        settings.dissipation = 0.0f;
        settings.coolingRate = 0.0f;
        settings.buoyancy = 0.0f;
        settings.vorticity = 0.0f;
        settings.pressureIterations = 8.0f;
        settings.smokeTurbulence = 4.0f;
        settings.smokeTurbulenceScale = 10.0f;
        settings.smokeTurbulenceOctaves = octaves;
        simulation.setSettings(settings);
        PyroSourceState source{};
        source.position = {0.0f, -0.2f, 0.0f};
        source.extent = {0.35f, 0.35f, 0.35f};
        source.density = 0.9f;
        simulation.setSources(std::span<const PyroSourceState>(&source, 1));
        for (int frame = 0; frame < 8; ++frame)
            simulation.step(1.0 / 60.0);
        return PyroFieldSnapshot{
            .resolution = simulation.fields().resolution(),
            .density = simulation.fields().densityStorage(),
            .velocity = simulation.fields().velocityStorage()};
    };

    PyroSimulationSettings singleBandSettings{};
    PyroSimulationSettings multiBandSettings = singleBandSettings;
    singleBandSettings.smokeTurbulenceOctaves = 1;
    multiBandSettings.smokeTurbulenceOctaves = 2;
    EXPECT_NE(hashSettings(singleBandSettings), hashSettings(multiBandSettings));
    PyroSimulation octaveClampProbe(domain);
    auto invalidOctaveSettings = singleBandSettings;
    invalidOctaveSettings.smokeTurbulenceOctaves = 0;
    octaveClampProbe.setSettings(invalidOctaveSettings);
    EXPECT_EQ(octaveClampProbe.settings().smokeTurbulenceOctaves, 1);
    invalidOctaveSettings.smokeTurbulenceOctaves =
        std::numeric_limits<std::uint8_t>::max();
    octaveClampProbe.setSettings(invalidOctaveSettings);
    EXPECT_EQ(octaveClampProbe.settings().smokeTurbulenceOctaves, 4);

    const auto singleBand = simulate(1);
    const auto multiBand = simulate(2);
    const auto repeatedMultiBand = simulate(2);
    ASSERT_EQ(multiBand.density.size(), repeatedMultiBand.density.size());
    ASSERT_EQ(multiBand.velocity.size(), repeatedMultiBand.velocity.size());
    EXPECT_EQ(multiBand.density, repeatedMultiBand.density);

    float maximumDensityDifference = 0.0f;
    float maximumVelocityDifference = 0.0f;
    for (std::size_t index = 0; index < multiBand.density.size(); ++index) {
        maximumDensityDifference = std::max(maximumDensityDifference,
            std::abs(multiBand.density[index] - singleBand.density[index]));
        const auto& actual = multiBand.velocity[index];
        const auto& repeated = repeatedMultiBand.velocity[index];
        const auto& single = singleBand.velocity[index];
        EXPECT_FLOAT_EQ(actual.x, repeated.x);
        EXPECT_FLOAT_EQ(actual.y, repeated.y);
        EXPECT_FLOAT_EQ(actual.z, repeated.z);
        maximumVelocityDifference = std::max({maximumVelocityDifference,
            std::abs(actual.x - single.x), std::abs(actual.y - single.y),
            std::abs(actual.z - single.z)});
    }
    EXPECT_GT(maximumDensityDifference, 1.0e-6f);
    EXPECT_GT(maximumVelocityDifference, 1.0e-5f);
}

TEST(PyroDeterminismTest,
     FixedStepAccumulatorProducesIdenticalFieldStateForEquivalentPartitions)
{
    constexpr double fixedStep = 1.0 / 64.0;
    PyroDomain domain{};
    domain.min = {-0.8f, -0.8f, -0.8f};
    domain.max = {0.8f, 0.8f, 0.8f};
    domain.voxelSize = 0.1f;
    domain.fixedTimeStep = fixedStep;

    PyroSimulationSettings settings{};
    settings.dissipation = 0.02f;
    settings.coolingRate = 0.1f;
    settings.buoyancy = 0.3f;
    settings.vorticity = 0.15f;
    settings.pressureIterations = 8.0f;
    settings.smokeTurbulence = 0.2f;
    settings.smokeTurbulenceScale = 7.0f;
    settings.highOrderDensityAdvection = true;

    PyroSourceState source{};
    source.position = {0.0f, -0.2f, 0.0f};
    source.extent = {0.3f, 0.3f, 0.3f};
    source.velocity = {0.1f, -0.3f, 0.05f};
    source.density = 0.7f;
    source.temperature = 0.3f;
    source.fuel = 0.2f;
    const std::array sources{source};

    PyroSimulation singleStepUpdates(domain);
    PyroSimulation partitionedUpdates(domain);
    const auto configure = [&](PyroSimulation& simulation) {
        simulation.setFixedTimeStep(fixedStep);
        simulation.setCacheInterval(0);
        simulation.setSettings(settings);
        simulation.setSources(sources);
    };
    configure(singleStepUpdates);
    configure(partitionedUpdates);

    for (int step = 0; step < 16; ++step) {
        singleStepUpdates.step(fixedStep);
    }
    for (const int stepCount : {3, 5, 8}) {
        partitionedUpdates.step(fixedStep * stepCount);
    }

    EXPECT_EQ(singleStepUpdates.frameIndex(), 16u);
    EXPECT_EQ(partitionedUpdates.frameIndex(), 16u);
    EXPECT_DOUBLE_EQ(singleStepUpdates.timeSeconds(), 16.0 * fixedStep);
    EXPECT_DOUBLE_EQ(partitionedUpdates.timeSeconds(), 16.0 * fixedStep);

    const auto& singleFields = singleStepUpdates.fields();
    const auto& partitionedFields = partitionedUpdates.fields();
    EXPECT_EQ(singleFields.densityStorage(), partitionedFields.densityStorage());
    EXPECT_EQ(singleFields.temperatureStorage(),
              partitionedFields.temperatureStorage());
    EXPECT_EQ(singleFields.fuelStorage(), partitionedFields.fuelStorage());
    EXPECT_EQ(singleFields.reactionStorage(), partitionedFields.reactionStorage());
    EXPECT_EQ(singleFields.pressureStorage(), partitionedFields.pressureStorage());
    EXPECT_EQ(singleFields.divergenceStorage(),
              partitionedFields.divergenceStorage());

    const auto& singleVelocity = singleFields.velocityStorage();
    const auto& partitionedVelocity = partitionedFields.velocityStorage();
    ASSERT_EQ(singleVelocity.size(), partitionedVelocity.size());
    for (std::size_t index = 0; index < singleVelocity.size(); ++index) {
        EXPECT_EQ(singleVelocity[index].x, partitionedVelocity[index].x);
        EXPECT_EQ(singleVelocity[index].y, partitionedVelocity[index].y);
        EXPECT_EQ(singleVelocity[index].z, partitionedVelocity[index].z);
    }
}

TEST(FluidDeterminismTest, ZeroDeltaIsNoOpAndLargeDeltaStaysFinite)
{
    FluidSolver2D solver(32, 32);
    solver.addDensity(16, 16, 1.0f);
    solver.addVelocity(16, 16, 1.0f, 1.0f);

    const float densityBefore = solver.getDensity(16, 16);
    solver.update(0.0f);
    EXPECT_EQ(solver.getDensity(16, 16), densityBefore);

    solver.update(1000.0f);
    for (int y = 0; y < 32; ++y) {
        for (int x = 0; x < 32; ++x) {
            float vx = 0.0f;
            float vy = 0.0f;
            solver.getVelocity(x, y, vx, vy);
            EXPECT_TRUE(std::isfinite(vx));
            EXPECT_TRUE(std::isfinite(vy));
            EXPECT_TRUE(std::isfinite(solver.getDensity(x, y)));
        }
    }
}

TEST(FluidSnapshotTest, RestoreReplaysDensityAndVelocityExactly)
{
    FluidSolver2D uninterrupted(24, 20);
    FluidSolver2D restored(24, 20);

    for (int step = 0; step < 18; ++step) {
        uninterrupted.addDensity(8 + step % 3, 9, 0.75f);
        uninterrupted.addVelocity(8 + step % 3, 9, 0.2f, -0.1f);
        uninterrupted.update(1.0f / 30.0f);
    }

    const FluidSnapshot2D checkpoint = uninterrupted.snapshot();
    ASSERT_TRUE(restored.canRestoreSnapshot(checkpoint));
    ASSERT_TRUE(restored.restoreSnapshot(checkpoint));

    for (int step = 0; step < 24; ++step) {
        for (FluidSolver2D* solver : {&uninterrupted, &restored}) {
            solver->addDensity(12, 5 + step % 4, 0.25f);
            solver->addVelocity(12, 5 + step % 4, -0.15f, 0.3f);
            solver->update(1.0f / 24.0f);
        }
    }

    for (int y = 0; y < uninterrupted.height(); ++y) {
        for (int x = 0; x < uninterrupted.width(); ++x) {
            EXPECT_EQ(uninterrupted.getDensity(x, y),
                      restored.getDensity(x, y));
            float uninterruptedVx = 0.0f;
            float uninterruptedVy = 0.0f;
            float restoredVx = 0.0f;
            float restoredVy = 0.0f;
            uninterrupted.getVelocity(x, y, uninterruptedVx, uninterruptedVy);
            restored.getVelocity(x, y, restoredVx, restoredVy);
            EXPECT_EQ(uninterruptedVx, restoredVx);
            EXPECT_EQ(uninterruptedVy, restoredVy);
        }
    }
}

TEST(FluidSnapshotTest, RejectsMismatchedResolutionWithoutMutation)
{
    FluidSolver2D solver(16, 12);
    solver.addDensity(7, 5, 1.0f);
    solver.addVelocity(7, 5, 0.5f, -0.25f);
    const FluidSnapshot2D before = solver.snapshot();

    FluidSolver2D otherResolution(12, 16);
    FluidSnapshot2D incompatible = otherResolution.snapshot();

    EXPECT_FALSE(solver.canRestoreSnapshot(incompatible));
    EXPECT_FALSE(solver.restoreSnapshot(incompatible));
    EXPECT_EQ(solver.getDensity(7, 5), before.density[7 + 5 * 16]);
    float vx = 0.0f;
    float vy = 0.0f;
    solver.getVelocity(7, 5, vx, vy);
    EXPECT_EQ(vx, before.velocityX[7 + 5 * 16]);
    EXPECT_EQ(vy, before.velocityY[7 + 5 * 16]);
}

TEST(FluidSnapshotTest, RejectsNonFiniteGridFieldsWithoutMutatingLiveSolver)
{
    FluidSolver2D solver(8, 8);
    solver.addDensity(3, 4, 0.75f);
    solver.addVelocity(3, 4, -0.5f, 0.25f);
    const FluidSnapshot2D before = solver.snapshot();

    using SnapshotMutator = void (*)(FluidSnapshot2D&);
    const std::array<SnapshotMutator, 9> corruptions{
        [](FluidSnapshot2D& state) { state.density[0] = std::numeric_limits<float>::quiet_NaN(); },
        [](FluidSnapshot2D& state) { state.densityPrev[0] = std::numeric_limits<float>::quiet_NaN(); },
        [](FluidSnapshot2D& state) { state.velocityX[0] = std::numeric_limits<float>::quiet_NaN(); },
        [](FluidSnapshot2D& state) { state.velocityY[0] = std::numeric_limits<float>::quiet_NaN(); },
        [](FluidSnapshot2D& state) { state.velocityXPrev[0] = std::numeric_limits<float>::quiet_NaN(); },
        [](FluidSnapshot2D& state) { state.velocityYPrev[0] = std::numeric_limits<float>::quiet_NaN(); },
        [](FluidSnapshot2D& state) { state.curl[0] = std::numeric_limits<float>::quiet_NaN(); },
        [](FluidSnapshot2D& state) { state.temperature[0] = std::numeric_limits<float>::quiet_NaN(); },
        [](FluidSnapshot2D& state) { state.temperaturePrev[0] = std::numeric_limits<float>::quiet_NaN(); },
    };
    const auto expectSameGrid = [](const FluidSnapshot2D& actual,
                                   const FluidSnapshot2D& expected) {
        EXPECT_TRUE(std::equal(actual.density.begin(), actual.density.end(),
                               expected.density.begin(), expected.density.end()));
        EXPECT_TRUE(std::equal(actual.densityPrev.begin(), actual.densityPrev.end(),
                               expected.densityPrev.begin(), expected.densityPrev.end()));
        EXPECT_TRUE(std::equal(actual.velocityX.begin(), actual.velocityX.end(),
                               expected.velocityX.begin(), expected.velocityX.end()));
        EXPECT_TRUE(std::equal(actual.velocityY.begin(), actual.velocityY.end(),
                               expected.velocityY.begin(), expected.velocityY.end()));
        EXPECT_TRUE(std::equal(actual.velocityXPrev.begin(), actual.velocityXPrev.end(),
                               expected.velocityXPrev.begin(), expected.velocityXPrev.end()));
        EXPECT_TRUE(std::equal(actual.velocityYPrev.begin(), actual.velocityYPrev.end(),
                               expected.velocityYPrev.begin(), expected.velocityYPrev.end()));
        EXPECT_TRUE(std::equal(actual.curl.begin(), actual.curl.end(),
                               expected.curl.begin(), expected.curl.end()));
        EXPECT_TRUE(std::equal(actual.temperature.begin(), actual.temperature.end(),
                               expected.temperature.begin(), expected.temperature.end()));
        EXPECT_TRUE(std::equal(actual.temperaturePrev.begin(), actual.temperaturePrev.end(),
                               expected.temperaturePrev.begin(), expected.temperaturePrev.end()));
    };

    for (const SnapshotMutator corrupt : corruptions) {
        FluidSnapshot2D invalid = before;
        corrupt(invalid);
        EXPECT_FALSE(solver.canRestoreSnapshot(invalid));
        EXPECT_FALSE(solver.restoreSnapshot(invalid));
        expectSameGrid(solver.snapshot(), before);
    }
}

TEST(MpmSnapshotTest, RestoreReplaysParticleAndClockStateExactly)
{
    MpmSolver2D uninterrupted;
    MpmSolver2D restored;
    configureMpmReplaySolver(uninterrupted);
    configureMpmReplaySolver(restored);
    ASSERT_EQ(uninterrupted.particleCount(), 9);
    ASSERT_EQ(restored.particleCount(), 9);

    constexpr float timeStep = 1.0f / 60.0f;
    for (int step = 0; step < 8; ++step) {
        uninterrupted.update(timeStep);
        restored.update(timeStep);
    }
    const MpmSnapshot2D checkpoint = uninterrupted.snapshot();
    ASSERT_TRUE(restored.canRestoreSnapshot(checkpoint));

    // Move the destination away from the checkpoint to prove restore replaces
    // the complete continuation state before replay begins.
    for (int step = 0; step < 3; ++step) {
        restored.update(timeStep);
    }
    ASSERT_TRUE(restored.restoreSnapshot(checkpoint));

    for (int step = 0; step < 16; ++step) {
        uninterrupted.update(timeStep);
        restored.update(timeStep);
    }
    expectSameMpmSnapshot(restored.snapshot(), uninterrupted.snapshot());
}

TEST(LiquidDeterminismTest, IdenticalInputsProduceIdenticalStates)
{
    LiquidSolver2D a;
    LiquidSolver2D b;
    configureLiquidSolver(a);
    configureLiquidSolver(b);
    a.reset(0.42f, 0.055f);
    b.reset(0.42f, 0.055f);

    for (int step = 0; step < 90; ++step) {
        if (step % 3 == 0) {
            EXPECT_EQ(a.emitFromOpening(3, 0.3f, 0.8f),
                      b.emitFromOpening(3, 0.3f, 0.8f));
        }
        a.update(1.0f / 30.0f);
        b.update(1.0f / 30.0f);
    }

    expectSameLiquidState(a.snapshot(), b.snapshot());
}

TEST(LiquidDeterminismTest, SnapshotRestoreReplaysExactly)
{
    LiquidSolver2D uninterrupted;
    LiquidSolver2D restored;
    configureLiquidSolver(uninterrupted);
    configureLiquidSolver(restored);
    uninterrupted.reset(0.35f, 0.06f);
    restored.reset(0.0f, 0.06f);

    for (int step = 0; step < 25; ++step) {
        uninterrupted.update(1.0f / 24.0f);
    }
    const LiquidSnapshot2D checkpoint = uninterrupted.snapshot();
    ASSERT_TRUE(restored.restore(checkpoint));

    for (int step = 0; step < 40; ++step) {
        if (step % 4 == 0) {
            EXPECT_EQ(uninterrupted.emitFromOpening(2, 0.2f, 0.6f),
                      restored.emitFromOpening(2, 0.2f, 0.6f));
        }
        uninterrupted.update(1.0f / 24.0f);
        restored.update(1.0f / 24.0f);
    }

    expectSameLiquidState(uninterrupted.snapshot(), restored.snapshot());
}

TEST(LiquidDeterminismTest, VelocityUsesTheLastSubstepDisplacement)
{
    LiquidSolver2D solver;
    solver.reset(0.0f, 0.1f);
    solver.setGravity(0.0f, 10.0f);
    solver.setViscosity(0.0f);
    solver.setSurfaceTension(0.0f);
    solver.setSubsteps(4);
    solver.setSolverIterations(1);
    LiquidSnapshot2D initial;
    initial.particles.assign({{0.5f, 0.5f, 0.0f, 0.0f}});
    ASSERT_TRUE(solver.restore(initial));

    solver.update(0.04f);

    ASSERT_EQ(solver.particles().size(), 1u);
    EXPECT_NEAR(solver.particles()[0].vy, 0.4f, 1.0e-5f)
        << "velocity should be reconstructed from the final substep, not the "
           "position at the beginning of the frame";
}

TEST(LiquidDeterminismTest, InvalidSnapshotIsRejectedWithoutMutation)
{
    LiquidSolver2D solver;
    solver.reset(0.25f, 0.055f);
    const LiquidSnapshot2D before = solver.snapshot();
    LiquidSnapshot2D invalid = before;
    ASSERT_FALSE(invalid.particles.empty());
    invalid.particles.front()->x = std::numeric_limits<float>::quiet_NaN();

    EXPECT_FALSE(solver.restore(invalid));
    expectSameLiquidState(before, solver.snapshot());
}

TEST(LiquidSurfaceTensionTest, PullsNearbySeparatedParticlesTogether)
{
    LiquidSnapshot2D initial;
    initial.particles.assign({
        {0.445f, 0.5f, 0.0f, 0.0f},
        {0.555f, 0.5f, 0.0f, 0.0f}});

    LiquidSolver2D withoutTension;
    LiquidSolver2D withTension;
    for (auto* solver : {&withoutTension, &withTension}) {
        solver->reset(0.0f, 0.1f);
        solver->setGravity(0.0f, 0.0f);
        solver->setViscosity(0.0f);
        solver->setSubsteps(1);
        solver->setSolverIterations(1);
        ASSERT_TRUE(solver->restore(initial));
    }
    withoutTension.setSurfaceTension(0.0f);
    withTension.setSurfaceTension(1.0f);

    withoutTension.update(1.0f / 30.0f);
    withTension.update(1.0f / 30.0f);

    const auto distance = [](const LiquidSolver2D& solver) {
        const auto& particles = solver.particles();
        return std::hypot(particles[1].x - particles[0].x,
                          particles[1].y - particles[0].y);
    };
    EXPECT_LT(distance(withTension), distance(withoutTension));
}

TEST(LiquidDensityConstraintTest, RelaxesOverCompressedParticleCluster)
{
    LiquidSnapshot2D initial;
    initial.particles.assign({
        {0.485f, 0.485f, 0.0f, 0.0f},
        {0.500f, 0.485f, 0.0f, 0.0f},
        {0.515f, 0.485f, 0.0f, 0.0f},
        {0.485f, 0.500f, 0.0f, 0.0f},
        {0.500f, 0.500f, 0.0f, 0.0f},
        {0.515f, 0.500f, 0.0f, 0.0f},
        {0.485f, 0.515f, 0.0f, 0.0f},
        {0.500f, 0.515f, 0.0f, 0.0f},
        {0.515f, 0.515f, 0.0f, 0.0f}});

    LiquidSolver2D solver;
    solver.reset(0.0f, 0.1f);
    solver.setGravity(0.0f, 0.0f);
    solver.setViscosity(0.0f);
    solver.setSurfaceTension(0.0f);
    solver.setSubsteps(1);
    solver.setSolverIterations(1);
    ASSERT_TRUE(solver.restore(initial));

    const auto meanSquaredPairDistance = [](const LiquidSolver2D& value) {
        const auto& particles = value.particles();
        double sum = 0.0;
        std::size_t pairCount = 0;
        for (std::size_t i = 0; i < particles.size(); ++i) {
            for (std::size_t j = i + 1; j < particles.size(); ++j) {
                const double dx = particles[i].x - particles[j].x;
                const double dy = particles[i].y - particles[j].y;
                sum += dx * dx + dy * dy;
                ++pairCount;
            }
        }
        return pairCount == 0 ? 0.0 : sum / static_cast<double>(pairCount);
    };
    const double before = meanSquaredPairDistance(solver);

    solver.update(1.0f / 30.0f);

    EXPECT_GT(meanSquaredPairDistance(solver), before);
    for (const auto& particle : solver.particles()) {
        EXPECT_TRUE(std::isfinite(particle.x));
        EXPECT_TRUE(std::isfinite(particle.y));
    }
}

TEST(LiquidInflowTest, OccupiedOpeningRejectsOverlappingParticles)
{
    LiquidSolver2D solver;
    solver.reset(0.0f, 0.055f);

    const std::size_t firstEmission =
        solver.emitFromOpening(128, 0.25f, 0.0f);
    const std::size_t blockedEmission =
        solver.emitFromOpening(128, 0.25f, 0.0f);

    EXPECT_GT(firstEmission, 0U);
    EXPECT_EQ(blockedEmission, 0U);
    EXPECT_EQ(solver.particles().size(), firstEmission);
}

TEST(LiquidInflowTest, PositionMovesSourceAlongOpening)
{
    LiquidSolver2D nearStart;
    LiquidSolver2D nearEnd;
    nearStart.reset(0.0f, 0.05f);
    nearEnd.reset(0.0f, 0.05f);

    ASSERT_EQ(nearStart.emitFromOpening(1, 0.0f, 0.5f, 0.2f), 1U);
    ASSERT_EQ(nearEnd.emitFromOpening(1, 0.0f, 0.5f, 0.8f), 1U);

    EXPECT_LT(nearStart.particles().front()->x,
              nearEnd.particles().front()->x);
    EXPECT_EQ(nearStart.particles().front()->y,
              nearEnd.particles().front()->y);
}

TEST(LiquidInflowTest, WideSourceAtEdgeStaysInsideOpeningSegment)
{
    LiquidSolver2D solver;
    solver.reset(0.0f, 0.05f);

    ASSERT_GT(solver.emitFromOpening(128, 1.0f, 0.5f, 0.0f), 0U);

    for (const auto& particle : solver.particles()) {
        EXPECT_GE(particle.x, 0.05f);
        EXPECT_LE(particle.x, 0.95f);
        EXPECT_GT(particle.y, 0.0f);
    }
}

TEST(LiquidInflowTest, NonFiniteControlsAreRejected)
{
    LiquidSolver2D solver;
    solver.reset(0.0f, 0.05f);
    const float nan = std::numeric_limits<float>::quiet_NaN();

    EXPECT_EQ(solver.emitFromOpening(1, nan, 0.5f, 0.5f), 0U);
    EXPECT_EQ(solver.emitFromOpening(1, 0.2f, nan, 0.5f), 0U);
    EXPECT_EQ(solver.emitFromOpening(1, 0.2f, 0.5f, nan), 0U);
    EXPECT_TRUE(solver.particles().empty());
}

TEST(LiquidInflowTest, PolygonOpeningEmitsInsideContainer)
{
    LiquidSolver2D solver;
    ASSERT_TRUE(solver.setContainerPolygon(
        NamedVector<LiquidContainerPoint2D>{
            ContainerName{"Test.LiquidInflowPolygon"},
            {{0.1f, 0.1f}, {0.9f, 0.1f}, {0.9f, 0.9f}, {0.1f, 0.9f}}},
        0));
    solver.reset(0.0f, 0.05f);

    const std::size_t emitted = solver.emitFromOpening(8, 0.5f, 1.0f);

    ASSERT_GT(emitted, 0U);
    for (const auto& particle : solver.particles()) {
        EXPECT_GT(particle.y, 0.1f);
        EXPECT_LT(particle.y, 0.9f);
        EXPECT_GT(particle.x, 0.1f);
        EXPECT_LT(particle.x, 0.9f);
        EXPECT_GT(particle.vy, 0.0f);
    }
}

TEST(LiquidOpeningTest, ManualSideEdgeControlsInflowAndEscape)
{
    LiquidSolver2D solver;
    ASSERT_TRUE(solver.setContainerPolygon(
        NamedVector<LiquidContainerPoint2D>{
            ContainerName{"Test.LiquidOpeningPolygon"},
            {{0.1f, 0.1f}, {0.9f, 0.1f}, {0.9f, 0.9f}, {0.1f, 0.9f}}},
        1));
    solver.reset(0.0f, 0.05f);

    ASSERT_GT(solver.emitFromOpening(4, 0.4f, 1.0f), 0U);
    for (const auto& particle : solver.particles()) {
        EXPECT_LT(particle.vx, 0.0f);
        EXPECT_GT(particle.x, 0.1f);
        EXPECT_LT(particle.x, 0.9f);
    }

    LiquidSnapshot2D crossing;
    crossing.particles.assign({
        {0.96f, 0.5f, 0.0f, 0.0f},
        {0.5f, 0.04f, 0.0f, 0.0f}});
    ASSERT_TRUE(solver.restore(crossing));
    const auto escaped = solver.takeEscapedParticles();

    ASSERT_EQ(escaped.size(), 1U);
    EXPECT_GT(escaped.front()->x, 0.9f);
    ASSERT_EQ(solver.particles().size(), 1U);
    EXPECT_LT(solver.particles().front()->y, 0.1f);
}

TEST(LiquidCollisionTest, HighSpeedParticleCannotTunnelThroughClosedPolygonEdge)
{
    LiquidSolver2D solver;
    ASSERT_TRUE(solver.setContainerPolygon(
        NamedVector<LiquidContainerPoint2D>{
            ContainerName{"Test.LiquidSweepPolygon"},
            {{0.1f, 0.1f}, {0.9f, 0.1f}, {0.9f, 0.9f}, {0.1f, 0.9f}}},
        0));
    solver.setGravity(0.0f, 0.0f);
    solver.setViscosity(0.0f);
    solver.setSubsteps(1);
    solver.setSolverIterations(1);
    solver.reset(0.0f, 0.05f);

    LiquidSnapshot2D initial;
    initial.particles.assign({{0.5f, 0.5f, 60.0f, 0.0f}});
    ASSERT_TRUE(solver.restore(initial));

    solver.update(1.0f / 30.0f);

    ASSERT_EQ(solver.particles().size(), 1U);
    const auto& particle = solver.particles()[0];
    EXPECT_LT(particle.x, 0.9f);
    EXPECT_GE(particle.x, 0.9f - solver.particleSpacing() * 0.5f - 1.0e-4f);
    EXPECT_NEAR(particle.vx, -16.8f, 1.0e-3f);
}

TEST(LiquidCollisionTest, HighSpeedParticleCanExitThroughPolygonOpening)
{
    LiquidSolver2D solver;
    ASSERT_TRUE(solver.setContainerPolygon(
        NamedVector<LiquidContainerPoint2D>{
            ContainerName{"Test.LiquidOpeningSweepPolygon"},
            {{0.1f, 0.1f}, {0.9f, 0.1f}, {0.9f, 0.9f}, {0.1f, 0.9f}}},
        2));  // The opening is the edge at y = 0.9.
    solver.setGravity(0.0f, 0.0f);
    solver.setViscosity(0.0f);
    solver.setSubsteps(1);
    solver.setSolverIterations(1);
    solver.reset(0.0f, 0.05f);

    LiquidSnapshot2D initial;
    initial.particles.assign({{0.5f, 0.86f, 0.0f, 60.0f}});
    ASSERT_TRUE(solver.restore(initial));

    solver.update(1.0f / 30.0f);

    ASSERT_EQ(solver.particles().size(), 1U);
    EXPECT_GT(solver.particles().front()->y, 0.9f);
    EXPECT_GT(solver.particles().front()->vy, 0.0f);
}

TEST(LiquidCollisionTest, ParticleAtWallContactCannotTunnelOnNextStep)
{
    LiquidSolver2D solver;
    ASSERT_TRUE(solver.setContainerPolygon(
        NamedVector<LiquidContainerPoint2D>{
            ContainerName{"Test.LiquidContactSweepPolygon"},
            {{0.1f, 0.1f}, {0.9f, 0.1f}, {0.9f, 0.9f}, {0.1f, 0.9f}}},
        0));
    solver.setGravity(0.0f, 0.0f);
    solver.setViscosity(0.0f);
    solver.setSubsteps(1);
    solver.setSolverIterations(1);
    solver.reset(0.0f, 0.05f);

    LiquidSnapshot2D initial;
    initial.particles.assign({{0.875f, 0.5f, 30.0f, 0.0f}});
    ASSERT_TRUE(solver.restore(initial));

    solver.update(1.0f / 30.0f);

    ASSERT_EQ(solver.particles().size(), 1U);
    EXPECT_LE(solver.particles().front()->x, 0.8751f);
    EXPECT_LT(solver.particles().front()->vx, 0.0f);
}

TEST(LiquidSpillTest, NeighborInteractionsAreDeterministic)
{
    NamedVector<LiquidSpillParticle2D> a{
        ContainerName{"Test.LiquidSpillParticles"}};
    for (int y = 0; y < 5; ++y) {
        for (int x = 0; x < 7; ++x) {
            LiquidSpillParticle2D particle;
            particle.x = static_cast<float>(x) * 5.0f;
            particle.y = static_cast<float>(y) * 5.0f;
            particle.vx = static_cast<float>(y - 2) * 0.4f;
            particle.vy = static_cast<float>(3 - x) * 0.3f;
            particle.size = 4.0f;
            a.push_back(particle);
        }
    }
    auto b = a;

    for (int step = 0; step < 60; ++step) {
        LiquidSolver2D::applySpillInteractions(a, 1.0f / 30.0f, 0.35f, 0.2f);
        LiquidSolver2D::applySpillInteractions(b, 1.0f / 30.0f, 0.35f, 0.2f);
    }

    ASSERT_EQ(a.size(), b.size());
    for (std::size_t i = 0; i < a.size(); ++i) {
        EXPECT_EQ(a[i].vx, b[i].vx);
        EXPECT_EQ(a[i].vy, b[i].vy);
    }
}

TEST(LiquidSurfaceTest, ExtractionIsDeterministicAndProducesAllLanes)
{
    NamedVector<LiquidSurfaceSample2D> samples{
        ContainerName{"Test.LiquidSurfaceSamples"}};
    for (int y = 0; y < 6; ++y) {
        for (int x = 0; x < 8; ++x) {
            LiquidSurfaceSample2D sample;
            sample.x = 80.0f + static_cast<float>(x) * 8.0f;
            sample.y = 60.0f + static_cast<float>(y) * 8.0f;
            sample.size = 12.0f;
            sample.vx = y == 0 ? 48.0f : 2.0f;
            sample.vy = y == 0 ? -24.0f : 1.0f;
            sample.foamBias = 1.0f;
            sample.collisionImpact = y == 5 ? 32.0f : 0.0f;
            samples.push_back(sample);
        }
    }

    const auto a = LiquidSolver2D::buildSurfaceSnapshot(samples, 4096);
    const auto b = LiquidSolver2D::buildSurfaceSnapshot(samples, 4096);

    EXPECT_FALSE(a.triangles.empty());
    EXPECT_FALSE(a.contourSegments.empty());
    EXPECT_FALSE(a.foamPoints.empty());
    expectSameSurfaceSnapshot(a, b);
}

TEST(LiquidSurfaceTest, SnapshotIntoReusesOutputCapacityAndMatchesValueApi)
{
    NamedVector<LiquidSurfaceSample2D> samples{
        ContainerName{"Test.ReusedLiquidSurfaceSamples"}};
    for (int y = 0; y < 8; ++y) {
        for (int x = 0; x < 12; ++x) {
            LiquidSurfaceSample2D sample;
            sample.x = 24.0f + static_cast<float>(x) * 6.0f;
            sample.y = 48.0f + static_cast<float>(y) * 6.0f;
            sample.size = 9.0f;
            sample.vx = x == 5 ? 18.0f : 1.0f;
            sample.foamBias = 0.7f;
            samples.push_back(sample);
        }
    }

    LiquidSurfaceSnapshot2D reused;
    LiquidSurfaceWorkspace2D workspace;
    LiquidSolver2D::buildSurfaceSnapshotInto(samples, reused, workspace);
    ASSERT_FALSE(reused.triangles.empty());
    ASSERT_FALSE(reused.contourSegments.empty());
    const auto triangleCapacity = reused.triangles.capacity();
    const auto contourCapacity = reused.contourSegments.capacity();
    const auto foamCapacity = reused.foamPoints.capacity();
    const auto validSampleCapacity = workspace.validSamples.capacity();
    const auto expected = LiquidSolver2D::buildSurfaceSnapshot(samples);

    LiquidSolver2D::buildSurfaceSnapshotInto(samples, reused, workspace);

    expectSameSurfaceSnapshot(expected, reused);
    EXPECT_EQ(reused.triangles.capacity(), triangleCapacity);
    EXPECT_EQ(reused.contourSegments.capacity(), contourCapacity);
    EXPECT_EQ(reused.foamPoints.capacity(), foamCapacity);
    EXPECT_EQ(workspace.validSamples.capacity(), validSampleCapacity);
}

TEST(LiquidSurfaceTest, TriangleVerticesRetainDensityForDepthShading)
{
    LiquidSurfaceSample2D sample;
    sample.x = 32.0f;
    sample.y = 32.0f;
    sample.size = 8.0f;
    const auto snapshot = LiquidSolver2D::buildSurfaceSnapshot(
        NamedVector<LiquidSurfaceSample2D>{
            ContainerName{"Test.LiquidCoverageShadingSamples"}, {sample}});

    ASSERT_FALSE(snapshot.triangles.empty());
    float minimumCoverage = std::numeric_limits<float>::max();
    float maximumCoverage = std::numeric_limits<float>::lowest();
    for (const auto& triangle : snapshot.triangles) {
        for (const float coverage : {triangle.coverageA, triangle.coverageB,
                                     triangle.coverageC}) {
            EXPECT_TRUE(std::isfinite(coverage));
            EXPECT_GE(coverage, 0.34f);
            minimumCoverage = std::min(minimumCoverage, coverage);
            maximumCoverage = std::max(maximumCoverage, coverage);
        }
    }
    EXPECT_NEAR(minimumCoverage, 0.34f, 1.0e-5f)
        << "the reconstructed edge should retain the density threshold";
    EXPECT_GT(maximumCoverage, minimumCoverage + 0.2f)
        << "interior coverage should be available to the renderer as a smooth depth cue";
}

TEST(LiquidSurfaceTest, FoamPointsRetainVelocityForDirectionalRendering)
{
    NamedVector<LiquidSurfaceSample2D> samples{
        ContainerName{"Test.DirectionalLiquidFoamSamples"}};
    LiquidSurfaceSample2D sample;
    sample.x = 12.0f;
    sample.y = 24.0f;
    sample.size = 8.0f;
    sample.vx = 0.0f;
    sample.vy = 40.0f;
    sample.foamBias = 1.0f;
    samples.push_back(sample);

    const auto snapshot = LiquidSolver2D::buildSurfaceSnapshot(samples, 4096);

    ASSERT_EQ(snapshot.foamPoints.size(), 1u);
    EXPECT_FLOAT_EQ(snapshot.foamPoints[0].vx, 0.0f);
    EXPECT_FLOAT_EQ(snapshot.foamPoints[0].vy, 40.0f);
}

TEST(LiquidSurfaceTest, LargeInputLodSamplingMatchesEquivalentSurfaceDensity)
{
    NamedVector<LiquidSurfaceSample2D> denseSamples{
        ContainerName{"Test.LargeLiquidSurfaceSamples"}};
    NamedVector<LiquidSurfaceSample2D> explicitlySampled{
        ContainerName{"Test.ExplicitlySampledLiquidSurfaceSamples"}};
    for (int i = 0; i < 8192; ++i) {
        LiquidSurfaceSample2D sample;
        sample.x = static_cast<float>(i % 128) * 3.0f;
        sample.y = static_cast<float>(i / 128) * 3.0f;
        sample.size = 6.0f;
        sample.vx = (i % 128) == 0 ? 40.0f : 0.0f;
        sample.foamBias = 0.5f;
        denseSamples.push_back(sample);
        if ((i % 2) == 0) {
            // The LOD path widens each retained sample by sqrt(stride) to
            // preserve approximate 2D sample coverage. Model that same
            // coverage in the explicit reference input.
            sample.size *= std::sqrt(2.0f);
            explicitlySampled.push_back(sample);
        }
    }

    const auto lodSnapshot =
        LiquidSolver2D::buildSurfaceSnapshot(denseSamples, 65536);
    const auto explicitSnapshot =
        LiquidSolver2D::buildSurfaceSnapshot(explicitlySampled, 65536);

    EXPECT_FALSE(lodSnapshot.triangles.empty());
    ASSERT_EQ(lodSnapshot.triangles.size(), explicitSnapshot.triangles.size());
    for (std::size_t i = 0; i < lodSnapshot.triangles.size(); ++i) {
        const auto& actual = lodSnapshot.triangles[i];
        const auto& expected = explicitSnapshot.triangles[i];
        EXPECT_FLOAT_EQ(actual.a.x, expected.a.x);
        EXPECT_FLOAT_EQ(actual.a.y, expected.a.y);
        EXPECT_FLOAT_EQ(actual.b.x, expected.b.x);
        EXPECT_FLOAT_EQ(actual.b.y, expected.b.y);
        EXPECT_FLOAT_EQ(actual.c.x, expected.c.x);
        EXPECT_FLOAT_EQ(actual.c.y, expected.c.y);
        EXPECT_FLOAT_EQ(actual.thickness, expected.thickness);
        EXPECT_FLOAT_EQ(actual.coverageA, expected.coverageA);
        EXPECT_FLOAT_EQ(actual.coverageB, expected.coverageB);
        EXPECT_FLOAT_EQ(actual.coverageC, expected.coverageC);
    }
    ASSERT_EQ(lodSnapshot.contourSegments.size(),
              explicitSnapshot.contourSegments.size());
    for (std::size_t i = 0; i < lodSnapshot.contourSegments.size(); ++i) {
        const auto& actual = lodSnapshot.contourSegments[i];
        const auto& expected = explicitSnapshot.contourSegments[i];
        EXPECT_FLOAT_EQ(actual.a.x, expected.a.x);
        EXPECT_FLOAT_EQ(actual.a.y, expected.a.y);
        EXPECT_FLOAT_EQ(actual.b.x, expected.b.x);
        EXPECT_FLOAT_EQ(actual.b.y, expected.b.y);
    }
}

TEST(LiquidSurfaceTest, SamplingStrideIncreasesImmediatelyAboveInputBudget)
{
    NamedVector<LiquidSurfaceSample2D> denseSamples{
        ContainerName{"Test.LiquidSurfaceSamplesAtLodBoundary"}};
    NamedVector<LiquidSurfaceSample2D> explicitlySampled{
        ContainerName{"Test.LiquidSurfaceSamplesAtLodBoundaryExplicit"}};
    for (int i = 0; i < 4097; ++i) {
        LiquidSurfaceSample2D sample;
        sample.x = 32.0f;
        sample.y = 48.0f;
        sample.size = 5.0f;
        sample.vx = (i % 13) == 0 ? 24.0f : 0.0f;
        sample.vy = (i % 17) == 0 ? -12.0f : 0.0f;
        sample.foamBias = 0.75f;
        sample.collisionImpact = (i % 19) == 0 ? 8.0f : 0.0f;
        denseSamples.push_back(sample);
        if ((i % 2) == 0) {
            sample.size *= std::sqrt(2.0f);
            explicitlySampled.push_back(sample);
        }
    }

    const auto lodSnapshot =
        LiquidSolver2D::buildSurfaceSnapshot(denseSamples, 4096);
    const auto explicitSnapshot =
        LiquidSolver2D::buildSurfaceSnapshot(explicitlySampled, 4096);

    ASSERT_FALSE(lodSnapshot.triangles.empty());
    ASSERT_EQ(lodSnapshot.triangles.size(), explicitSnapshot.triangles.size());
    for (std::size_t i = 0; i < lodSnapshot.triangles.size(); ++i) {
        const auto& actual = lodSnapshot.triangles[i];
        const auto& expected = explicitSnapshot.triangles[i];
        EXPECT_NEAR(actual.a.x, expected.a.x, 1.0e-4f);
        EXPECT_NEAR(actual.a.y, expected.a.y, 1.0e-4f);
        EXPECT_NEAR(actual.b.x, expected.b.x, 1.0e-4f);
        EXPECT_NEAR(actual.b.y, expected.b.y, 1.0e-4f);
        EXPECT_NEAR(actual.c.x, expected.c.x, 1.0e-4f);
        EXPECT_NEAR(actual.c.y, expected.c.y, 1.0e-4f);
        EXPECT_NEAR(actual.thickness, expected.thickness, 1.0e-4f);
        EXPECT_NEAR(actual.coverageA, expected.coverageA, 1.0e-4f);
        EXPECT_NEAR(actual.coverageB, expected.coverageB, 1.0e-4f);
        EXPECT_NEAR(actual.coverageC, expected.coverageC, 1.0e-4f);
    }
    ASSERT_EQ(lodSnapshot.contourSegments.size(),
              explicitSnapshot.contourSegments.size());
    for (std::size_t i = 0; i < lodSnapshot.contourSegments.size(); ++i) {
        const auto& actual = lodSnapshot.contourSegments[i];
        const auto& expected = explicitSnapshot.contourSegments[i];
        EXPECT_NEAR(actual.a.x, expected.a.x, 1.0e-4f);
        EXPECT_NEAR(actual.a.y, expected.a.y, 1.0e-4f);
        EXPECT_NEAR(actual.b.x, expected.b.x, 1.0e-4f);
        EXPECT_NEAR(actual.b.y, expected.b.y, 1.0e-4f);
    }
}

TEST(LiquidSurfaceTest, KeepsTheLastSampleAtTheExactDensityBudget)
{
    constexpr int maximumDensitySamples = 4096;
    NamedVector<LiquidSurfaceSample2D> samples{
        ContainerName{"Test.LiquidSurfaceExactDensityBudget"}};
    for (int i = 0; i < maximumDensitySamples; ++i) {
        LiquidSurfaceSample2D sample;
        sample.x = 0.0f;
        sample.y = 0.0f;
        sample.size = 8.0f;
        if (i == maximumDensitySamples - 1) {
            sample.x = 1000.0f;
            sample.y = 500.0f;
            sample.vx = 100.0f;
            sample.foamBias = 1.0f;
        }
        samples.push_back(sample);
    }

    const auto snapshot = LiquidSolver2D::buildSurfaceSnapshot(samples, 4096);

    const auto outlierFoam = std::find_if(
        snapshot.foamPoints.begin(), snapshot.foamPoints.end(),
        [](const LiquidFoamPoint2D& foam) {
            return std::abs(foam.position.x - 1000.0f) < 1.0e-4f &&
                   std::abs(foam.position.y - 500.0f) < 1.0e-4f;
        });
    ASSERT_NE(outlierFoam, snapshot.foamPoints.end())
        << "An input at the exact LOD budget must not be stride-sampled away";
    EXPECT_GT(outlierFoam->alpha, 0.08f);
}

TEST(LiquidSurfaceTest, InvalidSamplesDoNotReachRenderSnapshot)
{
    LiquidSurfaceSample2D invalidVelocity;
    invalidVelocity.x = 10.0f;
    invalidVelocity.y = 10.0f;
    invalidVelocity.size = 8.0f;
    invalidVelocity.vx = std::numeric_limits<float>::quiet_NaN();
    invalidVelocity.foamBias = 1.0f;

    LiquidSurfaceSample2D outOfRange;
    outOfRange.x = 20000000.0f;
    outOfRange.y = 10.0f;
    outOfRange.size = 8.0f;
    outOfRange.foamBias = 1.0f;

    const auto snapshot = LiquidSolver2D::buildSurfaceSnapshot(
        NamedVector<LiquidSurfaceSample2D>{
            ContainerName{"Test.InvalidLiquidSurfaceSamples"},
            {invalidVelocity, outOfRange}});

    EXPECT_TRUE(snapshot.triangles.empty());
    EXPECT_TRUE(snapshot.contourSegments.empty());
    EXPECT_TRUE(snapshot.foamPoints.empty());
}

TEST(LiquidSurfaceTest, CollisionImpactCanCreateFoamAfterMotionSlows)
{
    LiquidSurfaceSample2D impactSample;
    impactSample.x = 32.0f;
    impactSample.y = 32.0f;
    impactSample.size = 10.0f;
    impactSample.vx = 0.0f;
    impactSample.vy = 0.0f;
    impactSample.foamBias = 1.0f;
    impactSample.collisionImpact = 30.0f;

    const auto snapshot =
        LiquidSolver2D::buildSurfaceSnapshot(
            NamedVector<LiquidSurfaceSample2D>{
                ContainerName{"Test.ImpactLiquidSurfaceSamples"},
                {impactSample}});

    EXPECT_FALSE(snapshot.foamPoints.empty());
}

TEST(LiquidSurfaceTest, FoamOffsetMovesFoamWithoutMovingLiquidSurface)
{
    LiquidSurfaceSample2D sample;
    sample.x = 32.0f;
    sample.y = 32.0f;
    sample.size = 8.0f;
    sample.vx = 40.0f;
    sample.foamBias = 1.0f;
    const auto sourceSnapshot = LiquidSolver2D::buildSurfaceSnapshot(
        NamedVector<LiquidSurfaceSample2D>{
            ContainerName{"Test.LiquidFoamProjectionSource"}, {sample}});

    sample.foamOffsetY = 12.0f;
    const auto projectedSnapshot = LiquidSolver2D::buildSurfaceSnapshot(
        NamedVector<LiquidSurfaceSample2D>{
            ContainerName{"Test.LiquidFoamProjectionTarget"}, {sample}});

    ASSERT_FALSE(sourceSnapshot.foamPoints.empty());
    ASSERT_EQ(sourceSnapshot.foamPoints.size(),
              projectedSnapshot.foamPoints.size());
    EXPECT_FLOAT_EQ(projectedSnapshot.foamPoints[0].position.x,
                    sourceSnapshot.foamPoints[0].position.x);
    EXPECT_FLOAT_EQ(projectedSnapshot.foamPoints[0].position.y,
                    sourceSnapshot.foamPoints[0].position.y + 12.0f);
    ASSERT_EQ(sourceSnapshot.triangles.size(),
              projectedSnapshot.triangles.size());
    for (std::size_t i = 0; i < sourceSnapshot.triangles.size(); ++i) {
        EXPECT_FLOAT_EQ(sourceSnapshot.triangles[i].a.x,
                        projectedSnapshot.triangles[i].a.x);
        EXPECT_FLOAT_EQ(sourceSnapshot.triangles[i].a.y,
                        projectedSnapshot.triangles[i].a.y);
        EXPECT_FLOAT_EQ(sourceSnapshot.triangles[i].b.x,
                        projectedSnapshot.triangles[i].b.x);
        EXPECT_FLOAT_EQ(sourceSnapshot.triangles[i].b.y,
                        projectedSnapshot.triangles[i].b.y);
        EXPECT_FLOAT_EQ(sourceSnapshot.triangles[i].c.x,
                        projectedSnapshot.triangles[i].c.x);
        EXPECT_FLOAT_EQ(sourceSnapshot.triangles[i].c.y,
                        projectedSnapshot.triangles[i].c.y);
    }
}

TEST(SandSimDeterminismTest, DefaultSeedIsDeterministicAcrossInstances)
{
    SandSim2D a(32, 32);
    SandSim2D b(32, 32);

    a.fillCircle(16, 4, 4, SandMaterial::Sand);
    b.fillCircle(16, 4, 4, SandMaterial::Sand);
    a.setCell(8, 8, SandMaterial::Fire);
    b.setCell(8, 8, SandMaterial::Fire);
    a.setCell(24, 8, SandMaterial::Water);
    b.setCell(24, 8, SandMaterial::Water);

    for (int step = 0; step < 30; ++step) {
        a.update(1);
        b.update(1);
    }

    ASSERT_EQ(a.grid().size(), b.grid().size());
    for (std::size_t i = 0; i < a.grid().size(); ++i) {
        EXPECT_EQ(a.grid()[i], b.grid()[i]);
    }
}

TEST(PhysicsDeterminismTest, RevoluteAndSliderUseIndependentBodyLocalAnchors)
{
    Physics2D world;
    const auto first = world.addDynamicBox(10.0f, 20.0f, 8.0f, 8.0f);
    const auto second = world.addStaticAnchor(40.0f, 60.0f);
    ASSERT_TRUE(first);
    ASSERT_TRUE(second);

    const QVector2D firstAnchor(12.0f, 23.0f);
    const QVector2D secondAnchor(45.0f, 67.0f);
    const auto expectedFirst = first->worldToLocalPoint(firstAnchor);
    const auto expectedSecond = second->worldToLocalPoint(secondAnchor);
    const auto check = [&](b2JointId joint) {
        ASSERT_TRUE(b2Joint_IsValid(joint));
        const auto firstLocal = b2Joint_GetLocalAnchorA(joint);
        const auto secondLocal = b2Joint_GetLocalAnchorB(joint);
        EXPECT_FLOAT_EQ(firstLocal.x, expectedFirst.x());
        EXPECT_FLOAT_EQ(firstLocal.y, expectedFirst.y());
        EXPECT_FLOAT_EQ(secondLocal.x, expectedSecond.x());
        EXPECT_FLOAT_EQ(secondLocal.y, expectedSecond.y());
    };
    const auto revolute = world.addRevoluteJoint(first, second, firstAnchor,
                                                 secondAnchor, false, 0.0f, 0.0f);
    const auto slider = world.addPrismaticJoint(first, second, firstAnchor,
        secondAnchor, QVector2D(1.0f, 0.0f), false, 0.0f, 0.0f, false, 0.0f, 0.0f);
    check(revolute);
    check(slider);

    const LayerID firstKey;
    const LayerID secondKey;
    world.setLayerJoint(firstKey, revolute);
    world.setLayerJoint(secondKey, slider);
    world.removeLayerJoint(firstKey);
    EXPECT_FALSE(world.hasLayerJoint(firstKey));
    EXPECT_FALSE(b2Joint_IsValid(revolute));
    EXPECT_TRUE(world.hasLayerJoint(secondKey));
    EXPECT_TRUE(b2Joint_IsValid(slider));
}
