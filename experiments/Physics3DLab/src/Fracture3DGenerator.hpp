#pragma once

// Clean-room 3D Voronoi fracture generator for the isolated Physics3DLab
// trial. This header is trial-only code: it is not part of ArtifactCore and
// must not be copied into the production build until the adoption gate in
// docs/technical/PHYSICS_3D_RND_ADOPTION_GATE.md passes for this slice.
//
// Method (textbook convex-cell construction, no donor code):
//   1. Deterministic jittered-grid seed points inside an axis-aligned box.
//   2. Each cell is the box polyhedron clipped by the perpendicular-bisector
//      half-spaces of its nearest seed neighbours. Cell vertices are the
//      intersections of plane triples that satisfy every plane.
//   3. Cell volume is the divergence-theorem sum over the per-plane convex
//      faces (2D hull of the vertices lying on each plane).
// Only the K nearest neighbours (default 32) bound a cell; candidate
// vertices are still validated against all bisector planes, and the volume
// conservation check in the lab trial catches any missing material.

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>
#include <utility>
#include <vector>

namespace FractureLab {

struct Vec3 {
  double x = 0.0;
  double y = 0.0;
  double z = 0.0;

  Vec3 operator+(const Vec3& other) const { return {x + other.x, y + other.y, z + other.z}; }
  Vec3 operator-(const Vec3& other) const { return {x - other.x, y - other.y, z - other.z}; }
  Vec3 operator*(double scale) const { return {x * scale, y * scale, z * scale}; }
  double dot(const Vec3& other) const { return x * other.x + y * other.y + z * other.z; }
  Vec3 cross(const Vec3& other) const {
    return {y * other.z - z * other.y, z * other.x - x * other.z,
            x * other.y - y * other.x};
  }
  double lengthSquared() const { return dot(*this); }
  double length() const { return std::sqrt(lengthSquared()); }
  bool isFinite() const {
    return std::isfinite(x) && std::isfinite(y) && std::isfinite(z);
  }
};

struct Fragment3D {
  // Convex cell vertices in box-local coordinates (metres).
  std::vector<Vec3> points;
  // Mean of the cell vertices. Jolt computes the true centre of mass from
  // the hull shape; this value is only used for burst directions.
  Vec3 centroid;
  double volume = 0.0;
};

struct FractureSettings {
  std::uint64_t seed = 1;
  int fragmentCount = 27;
  // Box half extents in metres (box-local space, centred on the origin).
  double halfExtentX = 0.5;
  double halfExtentY = 0.5;
  double halfExtentZ = 0.5;
  int neighborCount = 32;
};

struct FractureResult {
  std::vector<Fragment3D> fragments;
  double totalVolume = 0.0;
  double expectedVolume = 0.0;
  int droppedFragments = 0;
};

namespace detail {

// SplitMix64: small deterministic PRNG with a fixed output stream for a
// given seed on every platform (integer arithmetic only).
inline std::uint64_t nextRandom(std::uint64_t& state) {
  state += 0x9E3779B97F4A7C15ULL;
  std::uint64_t value = state;
  value = (value ^ (value >> 30)) * 0xBF58476D1CE4E5B9ULL;
  value = (value ^ (value >> 27)) * 0x94D049BB133111EBULL;
  return value ^ (value >> 31);
}

inline double nextUniform(std::uint64_t& state) {
  // 53 significant bits scaled into [0, 1).
  return static_cast<double>(nextRandom(state) >> 11) *
         (1.0 / 9007199254740992.0);
}

// Half-space: normal . p <= offset (normal is unit length).
struct Plane {
  Vec3 normal;
  double offset = 0.0;
};

inline bool solveTriple(const Plane& a, const Plane& b, const Plane& c,
                        Vec3& outPoint) {
  const Vec3& r0 = a.normal;
  const Vec3& r1 = b.normal;
  const Vec3& r2 = c.normal;
  const double det = r0.dot(r1.cross(r2));
  if (std::abs(det) < 1e-12) {
    return false;
  }
  outPoint = (r1.cross(r2) * a.offset + r2.cross(r0) * b.offset +
              r0.cross(r1) * c.offset) *
             (1.0 / det);
  return outPoint.isFinite();
}

inline bool satisfiesAll(const Vec3& point, const std::vector<Plane>& planes,
                         double tolerance) {
  for (const Plane& plane : planes) {
    if (plane.normal.dot(point) > plane.offset + tolerance) {
      return false;
    }
  }
  return true;
}

// Monotone-chain 2D convex hull. Input order does not matter; the result is
// counter-clockwise without a repeated closing point.
inline std::vector<std::size_t> convexHull2D(
    const std::vector<std::pair<double, double>>& points) {
  std::vector<std::size_t> order(points.size());
  for (std::size_t i = 0; i < points.size(); ++i) {
    order[i] = i;
  }
  std::sort(order.begin(), order.end(), [&points](std::size_t lhs, std::size_t rhs) {
    if (points[lhs].first != points[rhs].first) {
      return points[lhs].first < points[rhs].first;
    }
    return points[lhs].second < points[rhs].second;
  });
  const auto cross = [&points](std::size_t o, std::size_t a, std::size_t b) {
    const auto& po = points[o];
    const auto& pa = points[a];
    const auto& pb = points[b];
    return (pa.first - po.first) * (pb.second - po.second) -
           (pa.second - po.second) * (pb.first - po.first);
  };
  std::vector<std::size_t> hull;
  for (const std::size_t index : order) {
    while (hull.size() >= 2 && cross(hull[hull.size() - 2], hull.back(), index) <= 0.0) {
      hull.pop_back();
    }
    hull.push_back(index);
  }
  const std::size_t lowerCount = hull.size();
  for (std::size_t k = order.size(); k-- > 0;) {
    const std::size_t index = order[k];
    while (hull.size() > lowerCount &&
           cross(hull[hull.size() - 2], hull.back(), index) <= 0.0) {
      hull.pop_back();
    }
    hull.push_back(index);
  }
  if (!hull.empty() && hull.front() == hull.back()) {
    hull.pop_back();
  }
  return hull;
}

// Divergence-theorem volume over the convex faces implied by the planes.
inline double cellVolume(const std::vector<Vec3>& vertices,
                         const std::vector<Plane>& planes) {
  double volume = 0.0;
  std::vector<std::pair<double, double>> projected;
  std::vector<std::size_t> faceVertexIndices;
  for (const Plane& plane : planes) {
    faceVertexIndices.clear();
    for (std::size_t i = 0; i < vertices.size(); ++i) {
      if (std::abs(plane.normal.dot(vertices[i]) - plane.offset) <= 1e-7) {
        faceVertexIndices.push_back(i);
      }
    }
    if (faceVertexIndices.size() < 3) {
      continue;
    }
    const Vec3 helper = std::abs(plane.normal.y) < 0.9
                            ? Vec3{0.0, 1.0, 0.0}
                            : Vec3{1.0, 0.0, 0.0};
    const Vec3 u = helper.cross(plane.normal);
    const double uLength = u.length();
    if (uLength < 1e-12) {
      continue;
    }
    const Vec3 uUnit = u * (1.0 / uLength);
    const Vec3 vUnit = plane.normal.cross(uUnit);
    projected.clear();
    projected.reserve(faceVertexIndices.size());
    for (const std::size_t index : faceVertexIndices) {
      projected.emplace_back(vertices[index].dot(uUnit),
                             vertices[index].dot(vUnit));
    }
    const std::vector<std::size_t> hull = convexHull2D(projected);
    if (hull.size() < 3) {
      continue;
    }
    std::vector<Vec3> face;
    face.reserve(hull.size());
    for (const std::size_t local : hull) {
      face.push_back(vertices[faceVertexIndices[local]]);
    }
    // Orient the fan outward (positive side of the plane normal).
    Vec3 newell;
    for (std::size_t i = 0; i < face.size(); ++i) {
      newell = newell + face[i].cross(face[(i + 1) % face.size()]);
    }
    if (newell.dot(plane.normal) < 0.0) {
      std::reverse(face.begin(), face.end());
    }
    for (std::size_t i = 1; i + 1 < face.size(); ++i) {
      volume += face.front().dot(face[i].cross(face[i + 1])) / 6.0;
    }
  }
  return std::abs(volume);
}

} // namespace detail

inline bool generateFracture3D(const FractureSettings& settings,
                               FractureResult& result, std::string& error) {
  result = FractureResult{};
  const double hx = settings.halfExtentX;
  const double hy = settings.halfExtentY;
  const double hz = settings.halfExtentZ;
  if (settings.fragmentCount < 1 || settings.fragmentCount > 256 ||
      settings.neighborCount < 4 || settings.neighborCount > 128 ||
      !(hx > 0.0) || !(hy > 0.0) || !(hz > 0.0) || !std::isfinite(hx) ||
      !std::isfinite(hy) || !std::isfinite(hz)) {
    error = "fracture settings are outside the bounded range";
    return false;
  }
  result.expectedVolume = 8.0 * hx * hy * hz;

  // --- Deterministic jittered-grid seed points ---------------------------
  const int count = settings.fragmentCount;
  int side = static_cast<int>(std::ceil(std::cbrt(static_cast<double>(count))));
  side = std::max(side, 1);
  const int cellCount = side * side * side;
  std::vector<int> cells(static_cast<std::size_t>(cellCount));
  for (int i = 0; i < cellCount; ++i) {
    cells[static_cast<std::size_t>(i)] = i;
  }
  std::uint64_t rngState = settings.seed;
  for (int i = 0; i < count; ++i) {
    const int pick = i + static_cast<int>(
                               detail::nextRandom(rngState) %
                               static_cast<std::uint64_t>(cellCount - i));
    std::swap(cells[static_cast<std::size_t>(i)],
              cells[static_cast<std::size_t>(pick)]);
  }
  std::vector<Vec3> seeds;
  seeds.reserve(static_cast<std::size_t>(count));
  const double cellX = 2.0 * hx / static_cast<double>(side);
  const double cellY = 2.0 * hy / static_cast<double>(side);
  const double cellZ = 2.0 * hz / static_cast<double>(side);
  for (int i = 0; i < count; ++i) {
    const int cell = cells[static_cast<std::size_t>(i)];
    const int gx = cell % side;
    const int gy = (cell / side) % side;
    const int gz = cell / (side * side);
    const double jitter = 0.35;
    Vec3 seed{-hx + (static_cast<double>(gx) + 0.5 +
                     (detail::nextUniform(rngState) * 2.0 - 1.0) * jitter) * cellX,
              -hy + (static_cast<double>(gy) + 0.5 +
                     (detail::nextUniform(rngState) * 2.0 - 1.0) * jitter) * cellY,
              -hz + (static_cast<double>(gz) + 0.5 +
                     (detail::nextUniform(rngState) * 2.0 - 1.0) * jitter) * cellZ};
    // Clamp jittered seeds inside the box.
    seed.x = std::max(-hx, std::min(hx, seed.x));
    seed.y = std::max(-hy, std::min(hy, seed.y));
    seed.z = std::max(-hz, std::min(hz, seed.z));
    for (const Vec3& existing : seeds) {
      if ((existing - seed).lengthSquared() < 1e-12) {
        error = "duplicate fracture seed point";
        return false;
      }
    }
    seeds.push_back(seed);
  }

  // --- Per-seed convex cells ---------------------------------------------
  const std::vector<detail::Plane> boxPlanes{
      {{1.0, 0.0, 0.0}, hx}, {{-1.0, 0.0, 0.0}, hx},
      {{0.0, 1.0, 0.0}, hy}, {{0.0, -1.0, 0.0}, hy},
      {{0.0, 0.0, 1.0}, hz}, {{0.0, 0.0, -1.0}, hz}};

  std::vector<std::pair<double, int>> distances;
  for (int i = 0; i < count; ++i) {
    distances.clear();
    for (int j = 0; j < count; ++j) {
      if (j != i) {
        distances.emplace_back(
            (seeds[static_cast<std::size_t>(i)] - seeds[static_cast<std::size_t>(j)])
                .lengthSquared(),
            j);
      }
    }
    std::sort(distances.begin(), distances.end());
    const int neighborUse =
        std::min(settings.neighborCount, static_cast<int>(distances.size()));

    std::vector<detail::Plane> allPlanes = boxPlanes;
    std::vector<detail::Plane> activePlanes = boxPlanes;
    for (int k = 0; k < static_cast<int>(distances.size()); ++k) {
      const Vec3& si = seeds[static_cast<std::size_t>(i)];
      const Vec3& sj = seeds[static_cast<std::size_t>(distances[static_cast<std::size_t>(k)].second)];
      const Vec3 normalRaw = sj - si;
      const double length = normalRaw.length();
      if (length < 1e-12) {
        continue;
      }
      const Vec3 normal = normalRaw * (1.0 / length);
      const detail::Plane plane{normal, normal.dot((si + sj) * 0.5)};
      allPlanes.push_back(plane);
      if (k < neighborUse) {
        activePlanes.push_back(plane);
      }
    }

    // Vertices from plane triples of the active set, validated globally.
    std::vector<Vec3> vertices;
    const std::size_t planeCount = activePlanes.size();
    Vec3 candidate;
    for (std::size_t a = 0; a < planeCount; ++a) {
      for (std::size_t b = a + 1; b < planeCount; ++b) {
        for (std::size_t c = b + 1; c < planeCount; ++c) {
          if (!detail::solveTriple(activePlanes[a], activePlanes[b],
                                   activePlanes[c], candidate)) {
            continue;
          }
          if (!detail::satisfiesAll(candidate, allPlanes, 1e-9)) {
            continue;
          }
          bool duplicate = false;
          for (const Vec3& vertex : vertices) {
            if ((vertex - candidate).lengthSquared() < 1e-14) {
              duplicate = true;
              break;
            }
          }
          if (!duplicate) {
            vertices.push_back(candidate);
          }
        }
      }
    }
    if (vertices.size() < 4) {
      ++result.droppedFragments;
      continue;
    }
    const double volume = detail::cellVolume(vertices, activePlanes);
    const double minimumVolume = result.expectedVolume * 1e-9;
    if (!(volume > minimumVolume) || !std::isfinite(volume)) {
      ++result.droppedFragments;
      continue;
    }
    Fragment3D fragment;
    fragment.points = vertices;
    fragment.volume = volume;
    for (const Vec3& vertex : vertices) {
      fragment.centroid = fragment.centroid + vertex;
    }
    fragment.centroid =
        fragment.centroid * (1.0 / static_cast<double>(vertices.size()));
    result.totalVolume += volume;
    result.fragments.push_back(std::move(fragment));
  }
  return !result.fragments.empty();
}

} // namespace FractureLab
