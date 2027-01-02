#include <gtest/gtest.h>
#include "../../ArtifactCore/include/Math/SimdKernel.hpp"
#include <algorithm>
#include <QMatrix3x3>
#include <QQuaternion>

#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>

#include <QMatrix4x4>
#include <QVector>
#include <QVector2D>
#include <QVector3D>
#include <QVector4D>

import Mesh;
import Transform.Hlper;
import Memory.SharedPtr;

using namespace ArtifactCore;

namespace {

SharedPtr<Mesh> makeQuad() {
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(4);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(0.0f, 0.0f, 0.0f);
    (*posAttr)[1] = QVector3D(1.0f, 0.0f, 0.0f);
    (*posAttr)[2] = QVector3D(1.0f, 1.0f, 0.0f);
    (*posAttr)[3] = QVector3D(0.0f, 1.0f, 0.0f);
    mesh->addPolygon({0, 1, 2});
    mesh->addPolygon({0, 2, 3});
    return mesh;
}

} // namespace

TEST(MeshGeometryTest, TopologyQuadUsesOriginalSharedEdges) {
    auto mesh = makeQuad();
    const auto s = mesh->analyzeTopology();
    EXPECT_TRUE(s.positionAnalysisAvailable);
    EXPECT_EQ(s.boundaryEdgeCount, 4);
    EXPECT_EQ(s.edgeCount, 5);
    EXPECT_EQ(s.validPolygonCount, 2);
    EXPECT_EQ(s.nonManifoldEdgeCount, 0);
    EXPECT_EQ(s.inconsistentWindingEdgeCount, 0);
    EXPECT_EQ(s.connectedComponentCount, 1);
    EXPECT_EQ(s.eulerCharacteristic, 1);
    EXPECT_EQ(s.degenerateTriangleCount, 0);
}

TEST(MeshGeometryTest, TopologyReportsDefectsAndIsolatedVertices) {
    Mesh mesh;
    mesh.setVertexCount(7);
    auto p = mesh.vertexAttributes().add<QVector3D>("position");
    (*p)[0] = QVector3D(0, 0, 0);
    (*p)[1] = QVector3D(1, 0, 0);
    (*p)[2] = QVector3D(0, 1, 0);
    (*p)[3] = QVector3D(0, -1, 0);
    (*p)[4] = QVector3D(2, 0, 0);
    mesh.addPolygon({0, 1, 2});
    mesh.addPolygon({0, 1, 3}); // same direction along 0-1
    mesh.addPolygon({0, 1, 4}); // third incident face, collinear
    mesh.addPolygon({2, 1, 0}); // reverse duplicate
    mesh.addPolygon({0, 0, 5}); // malformed
    mesh.addPolygon({0, 1, 99}); // out of range
    const auto s = mesh.analyzeTopology();
    EXPECT_EQ(s.invalidPolygonCount, 2);
    EXPECT_EQ(s.nonManifoldEdgeCount, 1);
    EXPECT_EQ(s.duplicateFaceCount, 1);
    EXPECT_EQ(s.degenerateTriangleCount, 2);
    EXPECT_EQ(s.isolatedVertexCount, 2);
    EXPECT_EQ(s.connectedComponentCount, 3);
}

TEST(MeshGeometryTest, TopologyDistinguishesWindingAndUnavailablePositions) {
    Mesh mesh;
    mesh.setVertexCount(4);
    mesh.addPolygon({0, 1, 2});
    mesh.addPolygon({0, 1, 3});
    auto s = mesh.analyzeTopology();
    EXPECT_FALSE(s.positionAnalysisAvailable);
    EXPECT_EQ(s.inconsistentWindingEdgeCount, 1);
    EXPECT_EQ(s.inconsistentWindingFaceCount, 2);
    auto p = mesh.vertexAttributes().add<QVector3D>("position");
    (*p)[0] = QVector3D(std::numeric_limits<float>::quiet_NaN(), 0, 0);
    s = mesh.analyzeTopology();
    EXPECT_TRUE(s.positionAnalysisAvailable);
    EXPECT_EQ(s.nonFinitePositionTriangleCount, 2);
    EXPECT_EQ(s.degenerateTriangleCount, 0);
}

TEST(MeshGeometryTest, TopologyClosedTetrahedronAndFaceCanonicalization) {
    Mesh mesh;
    mesh.setVertexCount(4);
    mesh.addPolygon({0, 2, 1});
    mesh.addPolygon({0, 1, 3});
    mesh.addPolygon({1, 2, 3});
    mesh.addPolygon({2, 0, 3});
    auto s = mesh.analyzeTopology();
    EXPECT_EQ(s.boundaryEdgeCount, 0);
    EXPECT_EQ(s.inconsistentWindingEdgeCount, 0);
    EXPECT_EQ(s.inconsistentWindingFaceCount, 0);
    EXPECT_EQ(s.eulerCharacteristic, 2);
    mesh.addPolygon({2, 1, 0});
    s = mesh.analyzeTopology();
    EXPECT_EQ(s.duplicateFaceCount, 1);
}

TEST(MeshGeometryTest, TopologyCanWeldSplitPositionsWithoutChangingMesh) {
    Mesh mesh;
    mesh.setVertexCount(6);
    auto p = mesh.vertexAttributes().add<QVector3D>("position");
    (*p)[0] = QVector3D(0, 0, 0); (*p)[1] = QVector3D(1, 0, 0); (*p)[2] = QVector3D(0, 1, 0);
    (*p)[3] = QVector3D(1, 0, 0); (*p)[4] = QVector3D(1, 1, 0); (*p)[5] = QVector3D(0, 1, 0);
    mesh.addPolygon({0, 1, 2});
    mesh.addPolygon({3, 4, 5});
    const auto original = mesh.analyzeTopology();
    const auto welded = mesh.analyzeTopology(0.0, true);
    EXPECT_EQ(original.topologyVertexCount, 6);
    EXPECT_EQ(original.boundaryEdgeCount, 6);
    EXPECT_EQ(original.connectedComponentCount, 2);
    EXPECT_TRUE(welded.topologyAnalysisAvailable);
    EXPECT_EQ(welded.topologyVertexCount, 4);
    EXPECT_EQ(welded.boundaryEdgeCount, 4);
    EXPECT_EQ(welded.connectedComponentCount, 1);
    EXPECT_EQ(welded.eulerCharacteristic, 1);
    EXPECT_EQ(mesh.vertexCount(), 6);
}

TEST(MeshGeometryTest, TopologyWeldingRequiresFinitePositions) {
    Mesh mesh;
    mesh.setVertexCount(3);
    mesh.addPolygon({0, 1, 2});
    EXPECT_FALSE(mesh.analyzeTopology(0.0, true).topologyAnalysisAvailable);
    auto p = mesh.vertexAttributes().add<QVector3D>("position");
    (*p)[1] = QVector3D(std::numeric_limits<float>::infinity(), 0, 0);
    EXPECT_FALSE(mesh.analyzeTopology(0.0, true).topologyAnalysisAvailable);
    EXPECT_TRUE(mesh.analyzeTopology().topologyAnalysisAvailable);
}

TEST(MeshGeometryTest, TopologyUsesFanAreaAndCallerTolerance) {
    Mesh mesh;
    mesh.setVertexCount(4);
    auto p = mesh.vertexAttributes().add<QVector3D>("position");
    (*p)[0] = QVector3D(0, 0, 0); (*p)[1] = QVector3D(2, 0, 0);
    (*p)[2] = QVector3D(2, 0.01f, 0); (*p)[3] = QVector3D(0, 1, 0);
    mesh.addPolygon({0, 1, 2, 3});
    const auto exact = mesh.analyzeTopology();
    const auto tolerant = mesh.analyzeTopology(0.02);
    EXPECT_EQ(exact.degenerateTriangleCount, 0);
    EXPECT_EQ(tolerant.degenerateTriangleCount, 1);
    EXPECT_EQ(tolerant.boundaryEdgeCount, 4);
    EXPECT_EQ(tolerant.eulerCharacteristic, 1);
}

TEST(MeshGeometryTest, SelfIntersectionFindsCrossingAndCoplanarOverlap) {
    Mesh mesh;
    mesh.setVertexCount(9);
    auto p = mesh.vertexAttributes().add<QVector3D>("position");
    (*p)[0] = QVector3D(0, 0, 0); (*p)[1] = QVector3D(2, 0, 0); (*p)[2] = QVector3D(0, 2, 0);
    (*p)[3] = QVector3D(0.5f, 0.5f, -1); (*p)[4] = QVector3D(0.5f, 0.5f, 1); (*p)[5] = QVector3D(1, 0.5f, 0);
    (*p)[6] = QVector3D(0.25f, 0.25f, 0); (*p)[7] = QVector3D(0.5f, 0.25f, 0); (*p)[8] = QVector3D(0.25f, 0.5f, 0);
    mesh.addPolygon({0, 1, 2});
    mesh.addPolygon({3, 4, 5});
    mesh.addPolygon({6, 7, 8});
    const auto s = mesh.analyzeSelfIntersections();
    EXPECT_TRUE(s.positionAnalysisAvailable);
    EXPECT_EQ(s.skippedTriangleCount, 0);
    EXPECT_EQ(s.intersectingPairCount, 2);
}

TEST(MeshGeometryTest, SelfIntersectionExcludesAdjacentAndSeparatedPairs) {
    Mesh mesh;
    mesh.setVertexCount(7);
    auto p = mesh.vertexAttributes().add<QVector3D>("position");
    (*p)[0] = QVector3D(0, 0, 0); (*p)[1] = QVector3D(1, 0, 0); (*p)[2] = QVector3D(0, 1, 0);
    (*p)[3] = QVector3D(1, 1, 0); (*p)[4] = QVector3D(3, 0, 0); (*p)[5] = QVector3D(4, 0, 0); (*p)[6] = QVector3D(3, 1, 0);
    mesh.addPolygon({0, 1, 2});
    mesh.addPolygon({1, 3, 2});
    mesh.addPolygon({4, 5, 6});
    const auto s = mesh.analyzeSelfIntersections();
    EXPECT_EQ(s.adjacentPairCount, 1);
    EXPECT_EQ(s.intersectingPairCount, 0);
}

TEST(MeshGeometryTest, SelfIntersectionReportsSplitVertexAndFanExclusions) {
    Mesh mesh;
    mesh.setVertexCount(7);
    auto p = mesh.vertexAttributes().add<QVector3D>("position");
    (*p)[0] = QVector3D(0, 0, 0); (*p)[1] = QVector3D(1, 0, 0);
    (*p)[2] = QVector3D(1, 1, 0); (*p)[3] = QVector3D(0, 1, 0);
    (*p)[4] = QVector3D(1, 0, 0); (*p)[5] = QVector3D(2, 0, 0);
    (*p)[6] = QVector3D(1, 1, 0);
    mesh.addPolygon({0, 1, 2, 3});
    mesh.addPolygon({4, 5, 6});
    const auto original = mesh.analyzeSelfIntersections();
    const auto welded = mesh.analyzeSelfIntersections(0.0, true);
    EXPECT_EQ(original.samePolygonPairCount, 1);
    EXPECT_EQ(original.intersectingPairCount, 2);
    EXPECT_EQ(welded.samePolygonPairCount, 1);
    EXPECT_EQ(welded.adjacentPairCount, 2);
    EXPECT_EQ(welded.intersectingPairCount, 0);
}

TEST(MeshGeometryTest, QuadNormalsPointUp) {
    auto mesh = makeQuad();
    mesh->computeVertexNormals();
    const auto normals = mesh->vertexAttributes().get<QVector3D>("normal");
    ASSERT_NE(normals, nullptr);
    for (int i = 0; i < 4; ++i) {
        EXPECT_FLOAT_EQ((*normals)[i].x(), 0.0f);
        EXPECT_FLOAT_EQ((*normals)[i].y(), 0.0f);
        EXPECT_FLOAT_EQ((*normals)[i].z(), 1.0f);
    }
}

TEST(MeshGeometryTest, RenderDataSnapshotMutationDoesNotChangeCachedData) {
    auto mesh = makeQuad();
    auto uvs = mesh->vertexAttributes().add<QVector2D>("uv");
    ASSERT_NE(uvs, nullptr);
    for (int index = 0; index < mesh->vertexCount(); ++index) {
        (*uvs)[index] = QVector2D(static_cast<float>(index),
                                  static_cast<float>(index + 10));
    }

    Mesh::RenderData returned = mesh->generateRenderData();
    ASSERT_EQ(returned.positions.size(), 6);
    ASSERT_EQ(returned.uvs.size(), 6);
    returned.positions[0] = QVector3D(99.0f, 98.0f, 97.0f);
    returned.uvs[0] = QVector2D(-5.0f, -6.0f);
    returned.indices[0] = 5;

    const Mesh::RenderData cachedAgain = mesh->generateRenderData();

    EXPECT_EQ(cachedAgain.positions[0], QVector3D(0.0f, 0.0f, 0.0f));
    EXPECT_EQ(cachedAgain.uvs[0], QVector2D(0.0f, 10.0f));
    EXPECT_EQ(cachedAgain.indices[0], 0u);
}

TEST(MeshGeometryTest, SinglePolygonQuadNormalsUseFanTriangulation) {
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(4);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(0.0f, 0.0f, 0.0f);
    (*posAttr)[1] = QVector3D(1.0f, 0.0f, 0.0f);
    (*posAttr)[2] = QVector3D(1.0f, 1.0f, 0.0f);
    (*posAttr)[3] = QVector3D(0.0f, 1.0f, 0.0f);
    mesh->addPolygon({0, 1, 2, 3});

    mesh->computeVertexNormals();

    const auto normals = mesh->vertexAttributes().get<QVector3D>("normal");
    ASSERT_NE(normals, nullptr);
    ASSERT_EQ(normals->size(), 4);
    for (int index = 0; index < normals->size(); ++index) {
        EXPECT_FLOAT_EQ((*normals)[index].x(), 0.0f);
        EXPECT_FLOAT_EQ((*normals)[index].y(), 0.0f);
        EXPECT_FLOAT_EQ((*normals)[index].z(), 1.0f);
    }
}

TEST(MeshGeometryTest, SharedVertexNormalsUseAreaWeightedFaceContributions) {
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(5);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(0.0f, 0.0f, 0.0f);
    (*posAttr)[1] = QVector3D(1.0f, 0.0f, 0.0f);
    (*posAttr)[2] = QVector3D(0.0f, 1.0f, 0.0f);
    (*posAttr)[3] = QVector3D(0.0f, 2.0f, 0.0f);
    (*posAttr)[4] = QVector3D(0.0f, 0.0f, 1.0f);
    mesh->addPolygon({0, 1, 2});
    mesh->addPolygon({0, 3, 4});

    mesh->computeVertexNormals();

    const auto normals = mesh->vertexAttributes().get<QVector3D>("normal");
    ASSERT_NE(normals, nullptr);
    const float inverseLength = 1.0f / std::sqrt(5.0f);
    EXPECT_NEAR((*normals)[0].x(), 2.0f * inverseLength, 1e-6f);
    EXPECT_FLOAT_EQ((*normals)[0].y(), 0.0f);
    EXPECT_NEAR((*normals)[0].z(), inverseLength, 1e-6f);
    EXPECT_FLOAT_EQ((*normals)[1].z(), 1.0f);
    EXPECT_FLOAT_EQ((*normals)[2].z(), 1.0f);
    EXPECT_FLOAT_EQ((*normals)[3].x(), 1.0f);
    EXPECT_FLOAT_EQ((*normals)[4].x(), 1.0f);
}

TEST(MeshGeometryTest, DegenerateTriangleFallsBackFinite) {
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(3);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(0.0f, 0.0f, 0.0f);
    (*posAttr)[1] = QVector3D(1.0f, 0.0f, 0.0f);
    (*posAttr)[2] = QVector3D(2.0f, 0.0f, 0.0f);
    mesh->addPolygon({0, 1, 2});
    mesh->computeVertexNormals();
    const auto normals = mesh->vertexAttributes().get<QVector3D>("normal");
    ASSERT_NE(normals, nullptr);
    for (int i = 0; i < 3; ++i) {
        EXPECT_TRUE(std::isfinite((*normals)[i].x()));
        EXPECT_TRUE(std::isfinite((*normals)[i].y()));
        EXPECT_TRUE(std::isfinite((*normals)[i].z()));
        EXPECT_FLOAT_EQ((*normals)[i].z(), 1.0f);
    }
}

TEST(MeshGeometryTest, OpposingFaceContributionsCancelToFallbackNormals) {
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(3);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(0.0f, 0.0f, 0.0f);
    (*posAttr)[1] = QVector3D(1.0f, 0.0f, 0.0f);
    (*posAttr)[2] = QVector3D(0.0f, 1.0f, 0.0f);
    mesh->addPolygon({0, 1, 2});
    mesh->addPolygon({0, 2, 1});

    mesh->computeVertexNormals();

    const auto normals = mesh->vertexAttributes().get<QVector3D>("normal");
    ASSERT_NE(normals, nullptr);
    ASSERT_EQ(normals->size(), 3);
    for (int index = 0; index < normals->size(); ++index) {
        EXPECT_EQ((*normals)[index], QVector3D(0.0f, 0.0f, 1.0f));
    }
}

TEST(MeshGeometryTest, NonFiniteTrianglePositionsProduceFiniteFallbackNormals) {
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(3);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(0.0f, 0.0f, 0.0f);
    (*posAttr)[1] = QVector3D(std::numeric_limits<float>::quiet_NaN(), 1.0f, 0.0f);
    (*posAttr)[2] = QVector3D(0.0f, 1.0f, 0.0f);
    mesh->addPolygon({0, 1, 2});

    mesh->computeVertexNormals();

    const auto normals = mesh->vertexAttributes().get<QVector3D>("normal");
    ASSERT_NE(normals, nullptr);
    ASSERT_EQ(normals->size(), 3);
    for (int index = 0; index < normals->size(); ++index) {
        EXPECT_TRUE(std::isfinite((*normals)[index].x()));
        EXPECT_TRUE(std::isfinite((*normals)[index].y()));
        EXPECT_TRUE(std::isfinite((*normals)[index].z()));
        EXPECT_EQ((*normals)[index], QVector3D(0.0f, 0.0f, 1.0f));
    }
}

TEST(MeshGeometryTest, PointCloudNormalsAreNoOp) {
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(2);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(0.0f, 0.0f, 0.0f);
    (*posAttr)[1] = QVector3D(1.0f, 1.0f, 1.0f);
    // No polygons: must not crash and must not create normals.
    mesh->computeVertexNormals();
    EXPECT_EQ(mesh->vertexAttributes().get<QVector3D>("normal"), nullptr);
}

TEST(MeshGeometryTest, BoundingSphereCoversBox) {
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(2);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(0.0f, 0.0f, 0.0f);
    (*posAttr)[1] = QVector3D(2.0f, 4.0f, 6.0f);
    mesh->updateBounds();
    const QVector3D center = mesh->boundingSphereCenter();
    EXPECT_FLOAT_EQ(center.x(), 1.0f);
    EXPECT_FLOAT_EQ(center.y(), 2.0f);
    EXPECT_FLOAT_EQ(center.z(), 3.0f);
    EXPECT_NEAR(mesh->boundingSphereRadius(), std::sqrt(14.0), 1e-5);
}

TEST(MeshGeometryTest, BoundsRecomputeAfterVertexPositionsChange) {
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(2);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(0.0f, 0.0f, 0.0f);
    (*posAttr)[1] = QVector3D(2.0f, 4.0f, 6.0f);
    mesh->updateBounds();
    ASSERT_EQ(mesh->boundingBoxMax(), QVector3D(2.0f, 4.0f, 6.0f));

    (*posAttr)[0] = QVector3D(-2.0f, 1.0f, 0.0f);
    (*posAttr)[1] = QVector3D(4.0f, 3.0f, 2.0f);
    mesh->updateBounds();

    EXPECT_EQ(mesh->boundingBoxMin(), QVector3D(-2.0f, 1.0f, 0.0f));
    EXPECT_EQ(mesh->boundingBoxMax(), QVector3D(4.0f, 3.0f, 2.0f));
    EXPECT_EQ(mesh->boundingSphereCenter(), QVector3D(1.0f, 2.0f, 1.0f));
    EXPECT_NEAR(mesh->boundingSphereRadius(), std::sqrt(11.0), 1.0e-5);
}

TEST(MeshGeometryTest, BoundsIgnoreNonFinitePositions)
{
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(3);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(-2.0f, 0.0f, 0.0f);
    (*posAttr)[1] = QVector3D(std::numeric_limits<float>::quiet_NaN(), 50.0f, 0.0f);
    (*posAttr)[2] = QVector3D(4.0f, 0.0f, 0.0f);

    mesh->updateBounds();

    EXPECT_FLOAT_EQ(mesh->boundingBoxMin().x(), -2.0f);
    EXPECT_FLOAT_EQ(mesh->boundingBoxMax().x(), 4.0f);
    EXPECT_FLOAT_EQ(mesh->boundingBoxMin().y(), 0.0f);
    EXPECT_FLOAT_EQ(mesh->boundingBoxMax().y(), 0.0f);
    EXPECT_FLOAT_EQ(mesh->boundingSphereCenter().x(), 1.0f);
    EXPECT_FLOAT_EQ(mesh->boundingSphereRadius(), 3.0f);
}

TEST(MeshGeometryTest, BoundsRemainFiniteWhenEveryPositionIsNonFinite)
{
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(3);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(std::numeric_limits<float>::quiet_NaN(), 1.0f, 2.0f);
    (*posAttr)[1] = QVector3D(std::numeric_limits<float>::infinity(), 3.0f, 4.0f);
    (*posAttr)[2] = QVector3D(5.0f, 6.0f,
                              -std::numeric_limits<float>::infinity());

    mesh->updateBounds();

    EXPECT_EQ(mesh->boundingBoxMin(), QVector3D(0.0f, 0.0f, 0.0f));
    EXPECT_EQ(mesh->boundingBoxMax(), QVector3D(0.0f, 0.0f, 0.0f));
    EXPECT_EQ(mesh->boundingSphereCenter(), QVector3D(0.0f, 0.0f, 0.0f));
    EXPECT_FLOAT_EQ(mesh->boundingSphereRadius(), 0.0f);
}

TEST(MeshGeometryTest, NormalGenerationSkipsInvalidPolygonIndices)
{
    auto mesh = makeShared<Mesh>();
    mesh->setVertexCount(4);
    auto posAttr = mesh->vertexAttributes().add<QVector3D>("position");
    (*posAttr)[0] = QVector3D(0.0f, 0.0f, 0.0f);
    (*posAttr)[1] = QVector3D(1.0f, 0.0f, 0.0f);
    (*posAttr)[2] = QVector3D(0.0f, 1.0f, 0.0f);
    (*posAttr)[3] = QVector3D(2.0f, 2.0f, 0.0f);
    mesh->addPolygon({0, 1, 9});
    mesh->addPolygon({0, 2, 1});

    mesh->computeVertexNormals();

    const auto normals = mesh->vertexAttributes().get<QVector3D>("normal");
    ASSERT_NE(normals, nullptr);
    for (int index = 0; index < 3; ++index) {
        EXPECT_FLOAT_EQ((*normals)[index].x(), 0.0f);
        EXPECT_FLOAT_EQ((*normals)[index].y(), 0.0f);
        EXPECT_FLOAT_EQ((*normals)[index].z(), -1.0f);
    }
    EXPECT_FLOAT_EQ((*normals)[3].z(), 1.0f);
}

TEST(MeshGeometryTest, PackedVertexTransformMatchesQtIncludingTailAndAlias) {
    QMatrix4x4 m;
    m.translate(4,-3,10);
    m.rotate(37,1,2,3);
    m.scale(-2,0.25f,3);
    QVector3D input[7], output[7];
    for (int i = 0; i < 7; ++i) input[i] = QVector3D(i, i-2, 3-i);
    for (bool perspective : {false,true}) {
        if (perspective) m(3,1) = 0.01f;
        transformMeshVertices(m,input,output,7);
        for (int i = 0; i < 7; ++i)
            EXPECT_LT((output[i]-m.map(input[i])).length(),1e-5f);
        transformMeshVertices(m,output,output,7);
        for (int i = 0; i < 7; ++i)
            EXPECT_LT((output[i]-m.map(m.map(input[i]))).length(),5e-5f);
    }
}

TEST(MeshGeometryTest, MorphBeforeSkinRestoresZeroWeightAndNeverCompounds) {
    auto mesh = makeQuad();
    mesh->computeVertexNormals();
    auto& attrs = mesh->vertexAttributes();
    auto indices = attrs.add<QVector4D>("boneIndices");
    auto weights = attrs.add<QVector4D>("boneWeights");
    (*indices)[0] = QVector4D(0,0,0,0);
    (*weights)[0] = QVector4D(1,0,0,0);
    Mesh::BlendShape shape;
    shape.weight = 0.5f;
    shape.positionOffsets = {QVector3D(2,0,0)};
    shape.normalOffsets = {QVector3D(0,2,0)};
    mesh->setBlendShapes({shape});
    QMatrix4x4 bone;
    bone.translate(5,0,0);
    bone.rotate(90,0,0,1);
    const QVector<QMatrix4x4> pose{bone};
    auto positions = attrs.get<QVector3D>("position");
    auto normals = attrs.get<QVector3D>("normal");
    for (int pass = 0; pass < 3; ++pass) {
        mesh->applyDeformers(pose);
        EXPECT_LT(((*positions)[0]-QVector3D(5,1,0)).length(),1e-5f);
        EXPECT_LT(((*normals)[0]-QVector3D(-1,0,1).normalized()).length(),1e-5f);
        EXPECT_EQ((*positions)[1],QVector3D(1,0,0));
    }
    mesh->setBlendShapeWeight(0,0);
    mesh->applyDeformers(pose);
    EXPECT_LT(((*positions)[0]-QVector3D(5,0,0)).length(),1e-5f);
    EXPECT_LT(((*normals)[0]-QVector3D(0,0,1)).length(),1e-5f);
}

TEST(MeshGeometryTest, SkinModesUseExtendedWeightsAndSkipInvalidInfluences) {
    Mesh mesh;
    mesh.setVertexCount(35);
    auto& attrs = mesh.vertexAttributes();
    auto pos = attrs.add<QVector3D>("position");
    auto ids = attrs.add<QVector4D>("boneIndices");
    auto weights = attrs.add<QVector4D>("boneWeights");
    auto extra = attrs.add<QVector4D>("boneIndicesExtra");
    auto more = attrs.add<QVector4D>("boneWeightsExtra");
    auto modes = attrs.add<float>("skinMethod");
    auto mix = attrs.add<float>("skinDQWeight");
    for (int i = 0; i < 35; ++i) {
        (*pos)[i] = QVector3D(1,0,0);
        (*ids)[i] = QVector4D(0,-1,0.5f,10);
        (*weights)[i] = QVector4D(1,8,8,8);
        (*extra)[i] = QVector4D(0,0,0,1);
        (*more)[i] = QVector4D(0,-1,std::numeric_limits<float>::quiet_NaN(),3);
        (*modes)[i] = static_cast<float>(i%4);
        (*mix)[i] = 0.25f;
    }
    QMatrix4x4 turn;
    turn.rotate(90,0,0,1);
    mesh.applySkinning({QMatrix4x4(),turn});
    const QVector3D linear(0.25f,0.75f,0);
    const float angle = 2*std::atan2(3.0f, std::sqrt(2.0f)+3.0f);
    const QVector3D dual(std::cos(angle),std::sin(angle),0);
    const QVector3D expected[]{linear,{0,1,0},dual,linear*0.75f+dual*0.25f};
    for (int i = 0; i < 35; ++i)
        EXPECT_LT(((*pos)[i]-expected[i%4]).length(),1e-5f) << i;
    mesh.applySkinning({QMatrix4x4(),QMatrix4x4()});
    for (int i = 0; i < 35; ++i)
        EXPECT_LT(((*pos)[i]-QVector3D(1,0,0)).length(),1e-5f);
}

TEST(MeshGeometryTest, NonRigidBoneUsesInverseTransposeAndDualFallback) {
    auto mesh = makeQuad();
    auto& attrs = mesh->vertexAttributes();
    auto normals = attrs.add<QVector3D>("normal");
    auto indices = attrs.add<QVector4D>("boneIndices");
    auto weights = attrs.add<QVector4D>("boneWeights");
    for (int i = 0; i < 4; ++i) {
        (*indices)[i] = QVector4D(0,0,0,0);
        (*weights)[i] = QVector4D(1,0,0,0);
        (*normals)[i] = QVector3D(1,1,0).normalized();
    }
    QMatrix4x4 scale;
    scale.scale(2,1,1);
    mesh->setSkinningMethod(Mesh::SkinningMethod::BlendedDualQuaternion);
    mesh->applySkinning({scale});
    EXPECT_LT(((*normals)[0]-QVector3D(0.5f,1,0).normalized()).length(),1e-5f);
    mesh->setSkinningMethod(Mesh::SkinningMethod::DualQuaternion);
    mesh->applySkinning({scale});
    EXPECT_LT(((*normals)[0]-QVector3D(1,1,0).normalized()).length(),1e-5f);
}

#ifdef ARTIFACT_D_MAT4
TEST(MeshGeometryTest, BonePaletteMatchesQtNormalMatrixAndRejectsNonRigidTransforms) {
    QMatrix4x4 matrices[5];
    matrices[0].translate(6,2,4);
    matrices[0].rotate(180,0,1,0);
    matrices[1].rotate(39,1,2,3);
    matrices[1].scale(2,0.5f,1);
    matrices[2].scale(-1,1,1);
    matrices[3].scale(1,0,1);
    matrices[4](0,1) = 0.75f;
    float palette[5*37]{};
    for (int i = 0; i < 5; ++i)
        std::copy_n(matrices[i].constData(),16,palette+i*37);
    artifact_d_bone_palette(palette,5,1);
    for (int i = 0; i < 5; ++i) {
        const auto n = matrices[i].normalMatrix();
        for (int c = 0; c < 3; ++c)
            for (int r = 0; r < 3; ++r)
                EXPECT_NEAR(palette[i*37+16+c*4+r],n(r,c),1e-5f);
        EXPECT_EQ(palette[i*37+36],i == 0 ? 1.0f : 0.0f);
    }
    ArtifactMeshInfluences input{};
    input.method = 2;
    input.weights[0] = 1;
    const QVector3D p(1,2,3);
    QVector3D output;
    artifact_d_mesh_skin(palette,5,&input,&p,nullptr,&output,nullptr,1);
    EXPECT_LT((output-matrices[0].map(p)).length(),1e-5f);
}

TEST(MeshGeometryTest, BoneEulerOrdersIncludeInversePostRotation) {
    constexpr int orders[][3]{{0,1,2},{0,2,1},{1,2,0},{1,0,2},{2,0,1},{2,1,0}};
    const QVector3D axes[]{{1,0,0},{0,1,0},{0,0,1}};
    const double angles[]{32,-74,123, 18,40,12, -13,54,8};
    const auto xyz = [&](int start) {
        QQuaternion result;
        for (int i = 0; i < 3; ++i)
            result = QQuaternion::fromAxisAndAngle(axes[i],float(angles[start+i]))*result;
        return result;
    };
    for (unsigned order = 0; order < 6; ++order) {
        QQuaternion animated;
        for (int axis : orders[order])
            animated = QQuaternion::fromAxisAndAngle(axes[axis],float(angles[axis]))*animated;
        const auto expected = xyz(3)*animated*xyz(6).conjugated();
        double q[4];
        artifact_d_bone_rotation(angles,order,q);
        const QQuaternion actual{float(q[3]),float(q[0]),float(q[1]),float(q[2])};
        for (const auto& axis : axes)
            EXPECT_LT((actual.rotatedVector(axis)-expected.rotatedVector(axis)).length(),1e-5f);
    }
}

TEST(MeshGeometryTest, BoneCurvesSolveTimeAndMixLinearAndHeldChannels) {
    double p[70]{}, result[10]{};
    std::fill_n(p+10,10,-1.0);
    // x(u) = u^2. At time 1/4, the value curve is sampled at u = 1/2.
    p[0] = 0.25; p[10] = 0; p[20] = 1.0/3;
    p[30] = 1; p[40] = 4; p[50] = 8; p[60] = 11;
    p[1] = 0.25; p[31] = -4; p[61] = 8;
    p[38] = p[68] = 17;
    ASSERT_TRUE(artifact_d_bone_curves(p,result));
    EXPECT_NEAR(result[0],6,1e-10);
    EXPECT_DOUBLE_EQ(result[1],-1);
    EXPECT_DOUBLE_EQ(result[8],17);
}

TEST(MeshGeometryTest, BoneHierarchyHandlesCompensationClusterOrderAndBindCancellation) {
    // Root scales X by two. Nodes 1, 2 and 3 use normal, ignored and
    // componentwise scale inheritance respectively, with no division by Y.
    int parents[]{-1,-2, 0,-2, 0,-1, 0,0};
    double trs[40]{}, scratch[140]{}, bind[48]{};
    for (int i = 0; i < 4; ++i) {
        auto* t = trs+10*i;
        t[0] = i ? 3.0 : 1000000000.0;
        t[6] = 1;
        t[7] = i ? 1 : 2;
        t[8] = i ? 1 : 0;
        t[9] = 1;
    }
    for (int i = 0; i < 3; ++i) {
        auto* m = bind+16*i;
        m[0] = m[5] = m[10] = m[15] = 1;
        m[12] = i == 0 ? -1000000000.0 : -500000000.0;
    }
    unsigned links[]{2,3,1};
    float pose[48]{};
    ASSERT_TRUE(artifact_d_bone_world(parents,trs,scratch,4,links,bind,pose,3));
    for (int i = 0; i < 3; ++i) {
        EXPECT_FLOAT_EQ(pose[16*i+12],6);
        EXPECT_FLOAT_EQ(pose[16*i],i == 0 ? 1 : 2);
        EXPECT_FLOAT_EQ(pose[16*i+5],i == 0 ? 1 : 0);
    }
    parents[2] = 1;
    EXPECT_FALSE(artifact_d_bone_world(parents,trs,scratch,4,links,bind,pose,3));
}
#endif

#ifdef ARTIFACT_D_MAT4
TEST(MeshGeometryTest, BonePivotsApplyScaleBeforeRotation)
{
    const double trs[]{10,20,30,0,0,90,2,3,1};
    const double q[]{0,0,0.7071067811865476,0.7071067811865476};
    const double pivots[]{1,2,0,3,4,0,5,6,0,7,8,0};
    double t[3]{};
    artifact_d_bone_pivot(trs,q,pivots,t);
    EXPECT_NEAR(t[0],28,1e-9);
    EXPECT_NEAR(t[1],31,1e-9);
    EXPECT_NEAR(t[2],30,1e-9);
}

TEST(MeshGeometryTest, WeightedLayerComposesRotationAndScaleThenAddsTranslation)
{
    double base[]{2,0,0,0,0,0,4,1,1};
    const double layer[]{10,0,0,0,0,90,9,1,1};
    double q[4]{};
    ASSERT_TRUE(artifact_d_bone_mix(base,layer,7|16|32|64,0.5,0,q));
    EXPECT_NEAR(base[0],6,1e-9);
    EXPECT_NEAR(base[6],6,1e-9);
    EXPECT_NEAR(q[2],0.3826834324,1e-8);
    EXPECT_NEAR(q[3],0.9238795325,1e-8);
    EXPECT_FALSE(artifact_d_bone_mix(base,layer,1|8,0.25,0,q));
    EXPECT_NEAR(base[0],8.5,1e-9);
    EXPECT_NEAR(base[6],6,1e-9);
}

TEST(MeshGeometryTest, BoneConstraintsRespectPoleAndMoveDescendants)
{
    const int parents[]{-1,-2,0,-2,1,-2};
    double world[105]{};
    for (int i = 0; i < 3; ++i) {
        for (int k = 0; k < 4; ++k) world[35*i+5*k] = 1;
        world[35*i+12] = i;
    }
    int scratch[3]{};
    const int chain[]{0,1,2};
    const double goal[]{1,1,0,0,1,0,1,1};
    ASSERT_TRUE(artifact_d_bone_constraint(parents,world,3,chain,goal,scratch));
    EXPECT_NEAR(world[47],0,1e-8);
    EXPECT_NEAR(world[48],1,1e-8);
    EXPECT_NEAR(world[82],1,1e-8);
    EXPECT_NEAR(world[83],1,1e-8);
    const int position[]{1,-1,-1};
    const double shift[]{0,1,4,0,0,0,0.5,0};
    ASSERT_TRUE(artifact_d_bone_constraint(parents,world,3,position,shift,scratch));
    EXPECT_DOUBLE_EQ(world[14],0);
    EXPECT_NEAR(world[49],2,1e-8);
    EXPECT_NEAR(world[84],2,1e-8);
}

TEST(MeshGeometryTest, InstanceRowsPreserveRotationScaleAndTranslation)
{
    const float columns[]{0,2,0,0, -3,0,0,0, 0,0,4,0, 7,8,9,1};
    const float expected[]{0,-3,0,7, 2,0,0,8, 0,0,4,9};
    float rows[12]{};
    artifact_d_instance_rows(columns,rows);
    for (int i = 0; i < 12; ++i) EXPECT_EQ(rows[i],expected[i]);
}

TEST(MeshGeometryTest, CanvasPointRoundTripAndNdc)
{
    const float state[]{100,80,10,20,2,90,200,100};
    float screen[2], local[2], ndc[2];
    artifact_d_canvas_point(state,55,40,0,screen);
    EXPECT_NEAR(screen[0],110,1e-4);
    EXPECT_NEAR(screen[1],110,1e-4);
    artifact_d_canvas_point(state,screen[0],screen[1],1,local);
    EXPECT_NEAR(local[0],55,1e-4);
    EXPECT_NEAR(local[1],40,1e-4);
    artifact_d_canvas_point(state,55,40,2,ndc);
    EXPECT_NEAR(ndc[0],0.1,1e-5);
    EXPECT_NEAR(ndc[1],-1.2,1e-5);
}

TEST(MeshGeometryTest, BoidPackingPreservesTypeBitsAndStride)
{
    const float p[]{1,2,3,4,5,6}, v[]{7,8,9,10,11,12};
    const unsigned type = 0xff123456u;
    float records[32]{};
    artifact_d_boid_pack(p,v,&type,1,2,records);
    unsigned bits;
    std::memcpy(&bits,records+3,sizeof(bits));
    EXPECT_EQ(bits,type);
    EXPECT_EQ(records[16],4);
    EXPECT_EQ(records[19],0);
    EXPECT_EQ(records[22],12);
    EXPECT_EQ(records[23],5);
    EXPECT_EQ(records[30],1);
}

TEST(MeshGeometryTest, FbxConnectionCyclesUseOriginalKeys)
{
    struct Node;
    struct Edge {
        Node* src;
        const char* source;
        std::size_t sourceLength;
        const char* destination;
        std::size_t destinationLength;
    };
    struct Node { Edge* data; std::size_t count; };
    constexpr unsigned layout[]{
        offsetof(Node,data),offsetof(Node,count),sizeof(Edge),offsetof(Edge,src),
        offsetof(Edge,source),offsetof(Edge,sourceLength),
        offsetof(Edge,destination),offsetof(Edge,destinationLength)};
    Node a{}, b{};
    Edge edges[]{{&b,"x",1,"x",1},{&a,"z",1,"y",1}};
    Edge back{&a,"y",1,"x",1};
    a = {edges,2};
    b = {&back,1};
    const void* last = nullptr;
    // Revisiting a through a different property is legal.
    EXPECT_EQ(artifact_d_fbx_follow(&a,"x",1,layout,&last),1);
    EXPECT_EQ(last,static_cast<const void*>(&edges[1]));
    edges[1].source = "x";
    EXPECT_EQ(artifact_d_fbx_follow(&a,"x",1,layout,&last),2);
    EXPECT_EQ(last,nullptr);
    edges[1].source = "y";
    EXPECT_EQ(artifact_d_fbx_follow(&a,"y",1,layout,&last),2);
    EXPECT_EQ(last,nullptr);
}

TEST(MeshGeometryTest, FbxCameraGateAndSceneUnits)
{
    double input[]{90,0,0,25.4, 2,1, 1,1,1, 4,1,100, 1,1,0, 0.1,2};
    double result[5]{};
    ASSERT_TRUE(artifact_d_fbx_camera(input,result));
    EXPECT_DOUBLE_EQ(result[0],90);
    EXPECT_NEAR(result[1],53.130102354,1e-7);
    EXPECT_NEAR(result[2],1.6,1e-10);
    EXPECT_NEAR(result[3],0.1,1e-10);
    EXPECT_NEAR(result[4],10,1e-10);
    input[12] = 3;
    ASSERT_TRUE(artifact_d_fbx_camera(input,result));
    EXPECT_NEAR(result[0],90,1e-6);
    EXPECT_NEAR(result[1],53.130102354,1e-6);
    input[3] = 0;
    EXPECT_FALSE(artifact_d_fbx_camera(input,result));
}

TEST(MeshGeometryTest, FbxLightPreservesHdrColorsAndConvertsPercent)
{
    const double input[]{2,0.25,0.5,350,15,35};
    double result[6]{};
    artifact_d_fbx_light(input,result);
    EXPECT_DOUBLE_EQ(result[0],2);
    EXPECT_DOUBLE_EQ(result[3],3.5);
    EXPECT_DOUBLE_EQ(result[4],15);
    EXPECT_DOUBLE_EQ(result[5],35);
}

TEST(MeshGeometryTest, FbxPhongShininessAndBlenderTransparency)
{
    double value[]{25,0,0}, result[3]{};
    artifact_d_fbx_material(value,1,result);
    EXPECT_NEAR(result[0],0.5,1e-10);
    value[0] = 0.25;
    artifact_d_fbx_material(value,2,result);
    for (double v : result) EXPECT_DOUBLE_EQ(v,0.75);
}

TEST(MeshGeometryTest, FbxConstraintOffsetRotationMultipliesOnLeft)
{
    const double channels[]{1,2,3, 180,0,0, 0,180,0, 4,5,6};
    double pose[10]{};
    artifact_d_fbx_constraint_pose(channels,pose);
    EXPECT_NEAR(pose[5],-1,1e-10);
    EXPECT_NEAR(pose[6],0,1e-10);
    EXPECT_DOUBLE_EQ(pose[0],1);
    EXPECT_DOUBLE_EQ(pose[9],6);
}

TEST(MeshGeometryTest, FbxConnectedChannelsBlendInSourceSpace)
{
    const double sample[]{10,20,30};
    double value[]{2,4,6};
    ASSERT_TRUE(artifact_d_fbx_driver(value,sample,1|16,0.5,0,0.999999999));
    EXPECT_DOUBLE_EQ(value[0],6);
    EXPECT_DOUBLE_EQ(value[1],12);
    EXPECT_DOUBLE_EQ(value[2],18);
    double rotation[]{0,0,0};
    const double z90[]{0,0,90};
    ASSERT_TRUE(artifact_d_fbx_driver(rotation,z90,2|16|32,0.5,2,0.999999999));
    EXPECT_NEAR(rotation[2],45,1e-9);
    double scale[]{4,1,1};
    const double factor[]{9,4,1};
    ASSERT_TRUE(artifact_d_fbx_driver(scale,factor,4|16|64,0.5,0,0.999999999));
    EXPECT_NEAR(scale[0],6,1e-9);
    EXPECT_NEAR(scale[1],2,1e-9);
}

TEST(MeshGeometryTest, FbxHelperScaleSeparatesTranslationFromInheritedScale)
{
    double trs[]{2,3,4, 10,20,30, 5,6,7};
    const double helper[]{-1,2,0};
    const double inherited[]{2,0.5,-3};
    artifact_d_fbx_scale(trs,helper,nullptr);
    EXPECT_DOUBLE_EQ(trs[6],5);
    artifact_d_fbx_scale(trs,nullptr,inherited);
    const double expected[]{-2,6,0, 10,20,30, 10,3,-21};
    for (int i = 0; i < 9; ++i) EXPECT_DOUBLE_EQ(trs[i],expected[i]);
}

TEST(MeshGeometryTest, FbxGeometryUsesLocalScaleAndMirroredRotation)
{
    const double trs[]{1,2,3, 0,0,90, 2,3,4};
    double m[16]{};
    artifact_d_fbx_geometry_trs(trs,0.5,1,m);
    EXPECT_NEAR(m[1],-2,1e-9);
    EXPECT_NEAR(m[4],3,1e-9);
    EXPECT_NEAR(m[10],4,1e-9);
    EXPECT_DOUBLE_EQ(m[12],-0.5);
    EXPECT_DOUBLE_EQ(m[13],1);
    EXPECT_DOUBLE_EQ(m[14],1.5);
}

TEST(MeshGeometryTest, FbxSceneGeometryOffsetFollowsNodeRotation)
{
    const double node[]{0,1,0,0, -1,0,0,0, 0,0,1,0, 4,5,6,1};
    const double geometry[]{1,0,0,0, 0,1,0,0, 0,0,1,0, 2,3,4,1};
    double result[16]{};
    artifact_d_fbx_geometry(node,geometry,result);
    EXPECT_DOUBLE_EQ(result[12],1);
    EXPECT_DOUBLE_EQ(result[13],7);
    EXPECT_DOUBLE_EQ(result[14],10);
    EXPECT_DOUBLE_EQ(result[15],1);
}

TEST(MeshGeometryTest, FbxProgressiveShapesClearPreviousWeightsAcrossZero)
{
    const double keys[]{-1,-0.5,0.25,0.5,1};
    double weights[5]{};
    artifact_d_fbx_shape_weights(keys,5,0.375,weights);
    EXPECT_DOUBLE_EQ(weights[2],0.5);
    EXPECT_DOUBLE_EQ(weights[3],0.5);
    EXPECT_DOUBLE_EQ(weights[4],0);
    artifact_d_fbx_shape_weights(keys,5,-0.75,weights);
    EXPECT_DOUBLE_EQ(weights[0],0.5);
    EXPECT_DOUBLE_EQ(weights[1],0.5);
    EXPECT_DOUBLE_EQ(weights[2],0);
    EXPECT_DOUBLE_EQ(weights[3],0);
    artifact_d_fbx_shape_weights(keys,5,0,weights);
    for (double w : weights) EXPECT_DOUBLE_EQ(w,0);
    artifact_d_fbx_shape_weights(keys+4,1,-0.2,weights);
    EXPECT_NEAR(weights[0],-0.2,1e-12);
}

TEST(MeshGeometryTest, FbxEulerRoundTripIncludesBothGimbalLocks)
{
    constexpr unsigned axis[][3]{{0,1,2},{0,2,1},{1,2,0},{1,0,2},{2,0,1},{2,1,0}};
    for (unsigned order = 0; order < 6; ++order) {
        for (double middle : {-90.0, 27.0, 90.0}) {
            SCOPED_TRACE(order);
            SCOPED_TRACE(middle);
            double angles[9]{17,-24,41}, q[4], recovered[9]{}, check[4];
            angles[axis[order][1]] = middle;
            artifact_d_bone_rotation(angles,order,q);
            ASSERT_TRUE(artifact_d_fbx_euler(q,order,0.999999999,recovered));
            if (std::abs(middle) == 90) EXPECT_DOUBLE_EQ(recovered[axis[order][0]],0);
            artifact_d_bone_rotation(recovered,order,check);
            double dot = 0;
            for (int k = 0; k < 4; ++k) dot += q[k]*check[k];
            EXPECT_NEAR(std::abs(dot),1,1e-10);
        }
    }
    EXPECT_EQ(artifact_d_fbx_channel("RotationOrder",13),9);
}

TEST(MeshGeometryTest, FbxExtrapolationUsesTicksAndFiniteRepeatLimits)
{
    double input[]{3.25,1,3,100,10,30,3,0.5,4}, result[2];
    ASSERT_EQ(artifact_d_fbx_extrapolate(input,0,-1,result),1);
    EXPECT_DOUBLE_EQ(result[0],30);
    ASSERT_EQ(artifact_d_fbx_extrapolate(input,3,-1,result),1);
    EXPECT_DOUBLE_EQ(result[0],32);
    ASSERT_EQ(artifact_d_fbx_extrapolate(input,1,-1,result),2);
    EXPECT_DOUBLE_EQ(result[0],1.25);
    ASSERT_EQ(artifact_d_fbx_extrapolate(input,2,-1,result),2);
    EXPECT_DOUBLE_EQ(result[0],2.75);
    input[0] = 0.75;
    ASSERT_EQ(artifact_d_fbx_extrapolate(input,4,-1,result),2);
    EXPECT_DOUBLE_EQ(result[0],2.75);
    EXPECT_DOUBLE_EQ(result[1],-20);
    input[0] = 9;
    ASSERT_EQ(artifact_d_fbx_extrapolate(input,4,2,result),2);
    EXPECT_DOUBLE_EQ(result[0],3);
    EXPECT_DOUBLE_EQ(result[1],40);
}

TEST(MeshGeometryTest, FbxPreAndPostAdjustmentsPrecedeMirroring)
{
    double pose[]{1,2,3, 0,0,0,1, 1,2,3};
    const double pre[]{1,0,0, 0,0,1,0, 2};
    const double post[]{0,0,0,1};
    artifact_d_fbx_adjust(pose,pre,post,3,0.5,1);
    const double expected[]{2,-2,3, 0,0,-1,0, 6,12,18};
    for (int i = 0; i < 10; ++i) EXPECT_DOUBLE_EQ(pose[i],expected[i]);
}

TEST(MeshGeometryTest, FbxFlatTimeHandlePreservesAdjacentLinearLane)
{
    double packet[70]{}, values[10]{};
    for (int i = 0; i < 10; ++i) packet[10+i] = -1;
    packet[0] = 1e-9;
    packet[10] = packet[20] = 0;
    packet[40] = 1.0/3;
    packet[50] = 2.0/3;
    packet[60] = 1;
    packet[1] = 0.5;
    packet[61] = 8;
    ASSERT_TRUE(artifact_d_bone_curves(packet,values));
    EXPECT_NEAR(values[0],0.001,1e-10);
    EXPECT_DOUBLE_EQ(values[1],4);
}

TEST(MeshGeometryTest, FbxDecompositionPreservesReflectionOffsetAndInverse)
{
    const double m[]{-2,0,0,0, 0,3,0,0, 0,0,4,0, 5,6,7,1};
    const double offset[]{1,2,3, 0,0,0,1, 1,1,1};
    double pose[10], inverse[16];
    ASSERT_TRUE(artifact_d_fbx_decompose(m,offset,pose,inverse));
    const double expected[]{3,12,19, 0,0,0,1, -2,3,4};
    for (int k = 0; k < 10; ++k) EXPECT_NEAR(pose[k],expected[k],1e-12);
    EXPECT_NEAR(inverse[0],-0.5,1e-12);
    EXPECT_NEAR(inverse[12],1.5,1e-12);
    EXPECT_NEAR(inverse[13],-4,1e-12);
    EXPECT_NEAR(inverse[14],-4.75,1e-12);
}

TEST(MeshGeometryTest, FbxHalfTurnsAndCollapsedScale)
{
    double m[16]{}, pose[10], inverse[16];
    m[15] = 1;
    for (int axis = 0; axis < 3; ++axis) {
        for (int i = 0; i < 3; ++i) m[5*i] = axis == i ? 1 : -1;
        ASSERT_TRUE(artifact_d_fbx_decompose(m,nullptr,pose,nullptr));
        EXPECT_DOUBLE_EQ(pose[3+axis],1);
        EXPECT_DOUBLE_EQ(pose[6],0);
    }
    m[0] = 0;
    ASSERT_TRUE(artifact_d_fbx_decompose(m,nullptr,pose,nullptr));
    EXPECT_DOUBLE_EQ(pose[7],0);
    EXPECT_FALSE(artifact_d_fbx_decompose(m,nullptr,pose,inverse));
}

TEST(MeshGeometryTest, FbxEvaluatedPropertiesWinOverInheritedValues)
{
    struct Prop {
        const char* name;
        std::size_t size;
        std::int64_t integer;
        double xyz[3];
    };
    constexpr unsigned layout[]{sizeof(Prop),offsetof(Prop,name),offsetof(Prop,size),
        offsetof(Prop,integer),offsetof(Prop,xyz),sizeof(double)};
    const Prop evaluated[]{{"Lcl Translation",15,0,{2,3,4}}};
    const Prop defaults[]{
        {"Lcl Scaling",11,0,{1,2,3}},
        {"Lcl Translation",15,0,{9,9,9}},
        {"WorldUpType",11,3,{}},
    };
    double values[36]{};
    unsigned mask = 1u|4u|(1u<<10);
    mask = artifact_d_fbx_props(evaluated,1,layout,mask,values);
    EXPECT_EQ(mask,4u|(1u<<10));
    EXPECT_EQ(artifact_d_fbx_props(defaults,3,layout,mask,values),0u);
    EXPECT_DOUBLE_EQ(values[0],2);
    EXPECT_DOUBLE_EQ(values[2],4);
    EXPECT_DOUBLE_EQ(values[7],2);
    EXPECT_DOUBLE_EQ(values[30],3);
    EXPECT_EQ(artifact_d_fbx_channel("RotationPivot",13),5);
    EXPECT_EQ(artifact_d_fbx_channel("RotationPivotX",14),-1);
}

TEST(MeshGeometryTest, FbxOffsetsRespectDisabledAxesAndRotationOrder)
{
    const double base[]{1,2,3, 0,0,0,1, 1,1,1};
    double target[]{4,5,6, 1,0,0,0, 2,3,4};
    const double offset[]{1,1,1, 0,1,0,0, 3,4,5};
    artifact_d_fbx_offset(base,target,offset,1u|56u|128u);
    const double expected[]{5,2,3, 0,0,1,0, 1,12,1};
    for (int i = 0; i < 10; ++i) EXPECT_DOUBLE_EQ(target[i],expected[i]);
}

TEST(MeshGeometryTest, FbxAnimationRangeIncludesOnlyMatchingElement)
{
    int elements[4]{};
    const int* table[]{elements,elements+1,elements+1,elements+3};
    unsigned first = 0;
    EXPECT_EQ(artifact_d_fbx_range(table,4,sizeof(table[0]),0,elements+1,&first),2u);
    EXPECT_EQ(first,1u);
    EXPECT_EQ(artifact_d_fbx_range(table,4,sizeof(table[0]),0,elements+2,&first),0u);
    EXPECT_EQ(first,3u);
}

TEST(MeshGeometryTest, AnimatedRotationPivotUsesVectorLayerWeights)
{
    double packet[70]{}, values[10]{}, pivots[12]{};
    for (int i = 0; i < 10; ++i) packet[10+i] = -1;
    packet[6] = 0.5;
    packet[66] = 8;
    ASSERT_TRUE(artifact_d_bone_curves(packet,values));
    double unused[4]{};
    artifact_d_bone_mix(pivots,values,4|16,0.5,0,unused);
    const double trs[]{0,0,0,0,0,180,1,1,1};
    const double q[]{0,0,1,0};
    double result[3]{};
    artifact_d_bone_pivot(trs,q,pivots,result);
    EXPECT_NEAR(result[0],4,1e-9);
    EXPECT_NEAR(result[1],0,1e-9);
}

TEST(MeshGeometryTest, ChainIKPreservesLengthsAndLeavesOtherRootsAlone)
{
    const int parents[]{-1,-2,0,-2,1,-2,2,-2,-1,-2};
    int path[10]{};
    double work[80]{}, world[175]{};
    for (int i = 0; i < 5; ++i) {
        for (int k = 0; k < 4; ++k) world[35*i+5*k] = 1;
        world[35*i+12] = i;
    }
    const double goal[]{1,1,1,0,1,0,1,1};
    EXPECT_FALSE(artifact_d_chain_ik(parents,world,5,0,3,goal,path,work,3));
    EXPECT_DOUBLE_EQ(world[117],3);
    ASSERT_TRUE(artifact_d_chain_ik(parents,world,5,0,3,goal,path,work,4));
    for (int k = 0; k < 3; ++k) EXPECT_NEAR(world[117+k],1,1e-5);
    for (int i = 1; i < 4; ++i) {
        double squared = 0;
        for (int k = 0; k < 3; ++k) {
            const double d = world[35*i+12+k]-world[35*(i-1)+12+k];
            squared += d*d;
        }
        EXPECT_NEAR(squared,1,1e-7);
    }
    const double farGoal[]{0,0,10,0,0,0,1,0};
    ASSERT_TRUE(artifact_d_chain_ik(parents,world,5,0,3,farGoal,path,work,4));
    EXPECT_NEAR(world[119],3,1e-7);
    EXPECT_DOUBLE_EQ(world[152],4);
}

TEST(MeshGeometryTest, AimAlignsForwardAndUpAndRejectsZeroDirection)
{
    double m[16]{}, result[16]{};
    for (int k = 0; k < 4; ++k) m[5*k] = 1;
    double directions[]{0,1,0, 1,0,0, 0,1,0, 0,0,1};
    ASSERT_TRUE(artifact_d_aim(m,directions,result));
    EXPECT_NEAR(result[1],1,1e-9);
    EXPECT_NEAR(result[6],1,1e-9);
    directions[1] = 0;
    EXPECT_FALSE(artifact_d_aim(m,directions,result));
}

TEST(MeshGeometryTest, PoseConstraintBlendsAndPropagatesToChildren)
{
    const int parents[]{-1,-2,0,-2};
    double world[70]{}, inverse[16]{};
    for (int k = 0; k < 4; ++k) inverse[5*k] = world[5*k] = world[35+5*k] = 1;
    world[47] = 1;
    double pose[]{0,0,0, 0,0,0,1, 1,1,1};
    const double target[]{4,0,0, 0,0,1,0, 3,1,1};
    artifact_d_pose_blend(pose,target,0.5);
    int scratch[2]{};
    ASSERT_TRUE(artifact_d_apply_pose(parents,world,2,0,pose,inverse,scratch));
    EXPECT_NEAR(world[47],2,1e-9);
    EXPECT_NEAR(world[48],2,1e-9);
}
#endif
