"""Small deterministic Cornell-room path tracer for NIV training targets.

The tracer estimates *indirect* irradiance only: a light hit on the first
surface interaction is direct illumination and is intentionally excluded.
It is a lab reference, not an Artifact renderer or a general path tracer.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


EPSILON = np.float32(1.0e-4)


@dataclass(frozen=True)
class Scene:
    triangles: np.ndarray
    normals: np.ndarray
    albedos: np.ndarray
    emissions: np.ndarray
    areas: np.ndarray
    box_bounds: tuple[tuple[np.ndarray, np.ndarray], ...]
    bounds_min: np.ndarray
    bounds_max: np.ndarray


def _add_quad(
    records: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]],
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    c: tuple[float, float, float],
    d: tuple[float, float, float],
    normal: tuple[float, float, float],
    albedo: tuple[float, float, float],
    emission: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    vertices = np.asarray((a, b, c, d), dtype=np.float32)
    n = np.asarray(normal, dtype=np.float32)
    n /= np.linalg.norm(n)
    rho = np.asarray(albedo, dtype=np.float32)
    le = np.asarray(emission, dtype=np.float32)
    for indices in ((0, 1, 2), (0, 2, 3)):
        tri = vertices[list(indices)]
        area = 0.5 * np.linalg.norm(np.cross(tri[1] - tri[0], tri[2] - tri[0]))
        records.append((tri, n.copy(), rho.copy(), le.copy(), np.zeros(1, dtype=np.float32), float(area)))


def _add_box(
    records: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]],
    lower: tuple[float, float, float],
    upper: tuple[float, float, float],
    albedo: tuple[float, float, float],
) -> None:
    x0, y0, z0 = lower
    x1, y1, z1 = upper
    _add_quad(records, (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0), (-1, 0, 0), albedo)
    _add_quad(records, (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), (1, 0, 0), albedo)
    _add_quad(records, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, -1, 0), albedo)
    _add_quad(records, (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (0, 1, 0), albedo)
    _add_quad(records, (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (0, 0, -1), albedo)
    _add_quad(records, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0, 0, 1), albedo)


def build_scene() -> Scene:
    records: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]] = []

    # Room interior: x=[-1,1], y=[0,2], z=[0,2]; the front is open.
    white = (0.74, 0.74, 0.74)
    _add_quad(records, (-1, 0, 0), (-1, 0, 2), (1, 0, 2), (1, 0, 0), (0, 1, 0), white)
    _add_quad(records, (-1, 2, 0), (1, 2, 0), (1, 2, 2), (-1, 2, 2), (0, -1, 0), white)
    _add_quad(records, (-1, 0, 2), (-1, 2, 2), (1, 2, 2), (1, 0, 2), (0, 0, -1), white)
    _add_quad(records, (-1, 0, 0), (-1, 2, 0), (-1, 2, 2), (-1, 0, 2), (1, 0, 0), (0.78, 0.16, 0.12))
    _add_quad(records, (1, 0, 0), (1, 0, 2), (1, 2, 2), (1, 2, 0), (-1, 0, 0), (0.12, 0.62, 0.18))

    # A compact downward-facing ceiling emitter.
    _add_quad(
        records,
        (-0.30, 1.985, 0.62), (0.30, 1.985, 0.62),
        (0.30, 1.985, 1.08), (-0.30, 1.985, 1.08),
        (0, -1, 0), (0, 0, 0), (13.0, 12.0, 10.0),
    )

    _add_box(records, (-0.68, 0.0, 0.72), (-0.18, 0.78, 1.20), (0.70, 0.70, 0.70))
    _add_box(records, (0.22, 0.0, 1.30), (0.65, 0.48, 1.76), (0.22, 0.32, 0.68))

    triangles = np.stack([record[0] for record in records]).astype(np.float32)
    normals = np.stack([record[1] for record in records]).astype(np.float32)
    albedos = np.stack([record[2] for record in records]).astype(np.float32)
    emissions = np.stack([record[3] for record in records]).astype(np.float32)
    areas = np.asarray([record[5] for record in records], dtype=np.float32)
    return Scene(
        triangles=triangles,
        normals=normals,
        albedos=albedos,
        emissions=emissions,
        areas=areas,
        box_bounds=(
            (np.asarray((-0.68, 0.0, 0.72), np.float32), np.asarray((-0.18, 0.78, 1.20), np.float32)),
            (np.asarray((0.22, 0.0, 1.30), np.float32), np.asarray((0.65, 0.48, 1.76), np.float32)),
        ),
        bounds_min=np.asarray((-1.0, 0.0, 0.0), dtype=np.float32),
        bounds_max=np.asarray((1.0, 2.0, 2.0), dtype=np.float32),
    )


def intersect(scene: Scene, origins: np.ndarray, directions: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    count = origins.shape[0]
    closest_t = np.full(count, np.inf, dtype=np.float32)
    closest_index = np.full(count, -1, dtype=np.int32)
    for index, tri in enumerate(scene.triangles):
        v0 = tri[0]
        edge1 = tri[1] - v0
        edge2 = tri[2] - v0
        pvec = np.cross(directions, edge2)
        det = pvec @ edge1
        valid_det = np.abs(det) > 1.0e-8
        safe_det = np.where(valid_det, det, 1.0)
        inv_det = 1.0 / safe_det
        tvec = origins - v0
        u = np.einsum("ij,ij->i", tvec, pvec) * inv_det
        qvec = np.cross(tvec, edge1)
        v = np.einsum("ij,ij->i", directions, qvec) * inv_det
        t = (qvec @ edge2) * inv_det
        hit = (
            valid_det
            & (u >= -1.0e-6)
            & (v >= -1.0e-6)
            & (u + v <= 1.000001)
            & (t > EPSILON)
            & (t < closest_t)
        )
        closest_t[hit] = t[hit]
        closest_index[hit] = index
    return closest_index, closest_t


def _cosine_directions(normals: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    count = normals.shape[0]
    u1 = rng.random(count, dtype=np.float32)
    u2 = rng.random(count, dtype=np.float32)
    radius = np.sqrt(u1)
    phi = np.float32(2.0 * np.pi) * u2
    local_x = radius * np.cos(phi)
    local_y = radius * np.sin(phi)
    local_z = np.sqrt(np.maximum(0.0, 1.0 - u1))

    helper = np.zeros_like(normals)
    use_z = np.abs(normals[:, 2]) < 0.9
    helper[use_z, 2] = 1.0
    helper[~use_z, 0] = 1.0
    tangent = np.cross(helper, normals)
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), 1.0e-8)
    bitangent = np.cross(normals, tangent)
    directions = (
        tangent * local_x[:, None]
        + bitangent * local_y[:, None]
        + normals * local_z[:, None]
    )
    directions /= np.maximum(np.linalg.norm(directions, axis=1, keepdims=True), 1.0e-8)
    return directions.astype(np.float32)


def estimate_indirect_irradiance(
    scene: Scene,
    positions: np.ndarray,
    normals: np.ndarray,
    samples_per_query: int,
    seed: int,
    max_bounces: int = 5,
    max_rays_per_chunk: int = 32768,
) -> np.ndarray:
    positions = np.asarray(positions, dtype=np.float32)
    normals = np.asarray(normals, dtype=np.float32)
    normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1.0e-8)
    rng = np.random.default_rng(seed)
    result = np.zeros((positions.shape[0], 3), dtype=np.float32)
    queries_per_chunk = max(1, max_rays_per_chunk // samples_per_query)

    for start in range(0, positions.shape[0], queries_per_chunk):
        end = min(start + queries_per_chunk, positions.shape[0])
        query_count = end - start
        origins = np.repeat(positions[start:end], samples_per_query, axis=0).copy()
        query_normals = np.repeat(normals[start:end], samples_per_query, axis=0)
        directions = _cosine_directions(query_normals, rng)
        origins += query_normals * EPSILON
        throughput = np.ones_like(origins)
        radiance = np.zeros_like(origins)
        active = np.ones(origins.shape[0], dtype=bool)

        for bounce in range(max_bounces):
            indices, distances = intersect(scene, origins, directions)
            valid = active & (indices >= 0)
            active[~valid] = False
            if not valid.any():
                break

            valid_indices = indices[valid]
            emissive = np.any(scene.emissions[valid_indices] > 0.0, axis=1)
            valid_rows = np.flatnonzero(valid)
            emitter_rows = valid_rows[emissive]
            if bounce > 0 and emitter_rows.size:
                emitter_indices = indices[emitter_rows]
                radiance[emitter_rows] += throughput[emitter_rows] * scene.emissions[emitter_indices]
            active[emitter_rows] = False

            diffuse_rows = valid_rows[~emissive]
            if bounce + 1 >= max_bounces or diffuse_rows.size == 0:
                active[diffuse_rows] = False
                break

            diffuse_indices = indices[diffuse_rows]
            throughput[diffuse_rows] *= scene.albedos[diffuse_indices]
            hit_positions = origins[diffuse_rows] + directions[diffuse_rows] * distances[diffuse_rows, None]
            hit_normals = scene.normals[diffuse_indices]
            directions[diffuse_rows] = _cosine_directions(hit_normals, rng)
            origins[diffuse_rows] = hit_positions + hit_normals * EPSILON

        path_radiance = radiance.reshape(query_count, samples_per_query, 3).mean(axis=1)
        result[start:end] = np.float32(np.pi) * path_radiance
    return result


def sample_queries(scene: Scene, count: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    surface_count = count // 2
    volume_count = count - surface_count
    eligible = np.flatnonzero(np.max(scene.emissions, axis=1) == 0.0)
    weights = scene.areas[eligible]
    weights = weights / weights.sum()
    triangle_ids = rng.choice(eligible, size=surface_count, p=weights)
    u = np.sqrt(rng.random(surface_count, dtype=np.float32))
    v = rng.random(surface_count, dtype=np.float32)
    triangles = scene.triangles[triangle_ids]
    surface_positions = (
        (1.0 - u[:, None]) * triangles[:, 0]
        + (u * (1.0 - v))[:, None] * triangles[:, 1]
        + (u * v)[:, None] * triangles[:, 2]
    ).astype(np.float32)
    surface_normals = scene.normals[triangle_ids].copy()

    volume_positions: list[np.ndarray] = []
    pending = volume_count
    while pending:
        batch = max(pending * 2, 64)
        candidate = rng.uniform(scene.bounds_min + 0.025, scene.bounds_max - 0.025, size=(batch, 3)).astype(np.float32)
        inside = np.zeros(batch, dtype=bool)
        for lower, upper in scene.box_bounds:
            inside |= np.all((candidate >= lower) & (candidate <= upper), axis=1)
        accepted = candidate[~inside][:pending]
        volume_positions.append(accepted)
        pending -= accepted.shape[0]
    free_positions = np.concatenate(volume_positions, axis=0)
    direction = rng.normal(size=(volume_count, 3)).astype(np.float32)
    direction /= np.maximum(np.linalg.norm(direction, axis=1, keepdims=True), 1.0e-8)

    positions = np.concatenate((surface_positions, free_positions), axis=0)
    normals = np.concatenate((surface_normals, direction), axis=0)
    order = rng.permutation(count)
    return positions[order], normals[order]


def primary_buffer(scene: Scene, width: int, height: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    xs = np.linspace(-0.98, 0.98, width, dtype=np.float32)
    ys = np.linspace(0.04, 1.96, height, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)
    origins = np.stack((xx.ravel(), yy.ravel(), np.full(width * height, -0.5, np.float32)), axis=1)
    directions = np.zeros_like(origins)
    directions[:, 2] = 1.0
    triangle_ids, distances = intersect(scene, origins, directions)
    valid = triangle_ids >= 0
    pixels = np.flatnonzero(valid)
    ids = triangle_ids[valid]
    positions = origins[valid] + directions[valid] * distances[valid, None]
    normals = scene.normals[ids].copy()
    albedos = scene.albedos[ids].copy()
    non_emissive = np.max(scene.emissions[ids], axis=1) == 0.0
    valid_pixels = pixels[non_emissive]
    return valid_pixels, positions[non_emissive], normals[non_emissive], albedos[non_emissive]
