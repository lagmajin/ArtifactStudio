#!/usr/bin/env python3
"""Convert the pinned Khronos GLB fixtures to Artifact's OBJ/MTL input path."""

from __future__ import annotations

import base64
import argparse
import ctypes
import hashlib
import json
import struct
from datetime import date
from pathlib import Path
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parent
OUTPUT_ROOT = ROOT / "importable"
SOURCES = {
    "Avocado": {
        "filename": "Avocado.glb",
        "sha256": "CCC9C3CE56423720B09399C2351537207CD5A65F859F9E6E2F30922762F3ABD4",
        "license": "CC0-1.0",
    },
    "MetalRoughSpheres": {
        "filename": "MetalRoughSpheres.glb",
        "sha256": "450C05557B0823A10835E32C05CAF77A7B175EBA94516555C1C9BB084F563F01",
        "license": "CC-BY-4.0",
    },
}

COMPONENTS = {
    5120: ("b", 1),
    5121: ("B", 1),
    5122: ("h", 2),
    5123: ("H", 2),
    5125: ("I", 4),
    5126: ("f", 4),
}
TYPE_WIDTH = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT2": 4,
    "MAT3": 9,
    "MAT4": 16,
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def read_glb(path: Path) -> tuple[dict, bytes]:
    data = path.read_bytes()
    if len(data) < 20:
        raise ValueError(f"Truncated GLB: {path}")
    magic, version, total_length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2 or total_length != len(data):
        raise ValueError(f"Invalid GLB 2.0 header: {path}")

    document = None
    binary = b""
    offset = 12
    while offset < total_length:
        chunk_length, chunk_type = struct.unpack_from("<II", data, offset)
        offset += 8
        chunk = data[offset:offset + chunk_length]
        if len(chunk) != chunk_length:
            raise ValueError(f"Truncated GLB chunk: {path}")
        offset += chunk_length
        if chunk_type == 0x4E4F534A:
            document = json.loads(chunk.rstrip(b" \t\r\n\0"))
        elif chunk_type == 0x004E4942:
            binary = chunk
    if document is None:
        raise ValueError(f"GLB has no JSON chunk: {path}")
    if len(document.get("buffers", [])) != 1:
        raise ValueError(f"Expected one GLB buffer: {path}")
    return document, binary


def accessor_values(document: dict, binary: bytes, accessor_index: int) -> list[tuple]:
    accessors = document["accessors"]
    views = document["bufferViews"]
    accessor = accessors[accessor_index]
    if "sparse" in accessor:
        raise ValueError("Sparse accessors are not used by the pinned fixtures")
    view = views[accessor["bufferView"]]
    if view.get("buffer", 0) != 0:
        raise ValueError("The pinned GLB fixtures must use their first buffer")
    component_type = accessor["componentType"]
    format_code, component_size = COMPONENTS[component_type]
    width = TYPE_WIDTH[accessor["type"]]
    element_size = component_size * width
    stride = view.get("byteStride", element_size)
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    normalized = accessor.get("normalized", False)
    values = []
    for index in range(accessor["count"]):
        offset = start + index * stride
        value = struct.unpack_from("<" + format_code * width, binary, offset)
        if normalized and component_type != 5126:
            if component_type in (5120, 5122):
                maximum = (1 << (component_size * 8 - 1)) - 1
                value = tuple(max(item / maximum, -1.0) for item in value)
            else:
                maximum = (1 << (component_size * 8)) - 1
                value = tuple(item / maximum for item in value)
        values.append(value)
    return values


def image_bytes(document: dict, binary: bytes, image: dict) -> bytes:
    if "bufferView" in image:
        view = document["bufferViews"][image["bufferView"]]
        if view.get("buffer", 0) != 0:
            raise ValueError("Embedded image uses an unexpected GLB buffer")
        start = view.get("byteOffset", 0)
        return binary[start:start + view["byteLength"]]
    uri = image.get("uri", "")
    if uri.startswith("data:"):
        return base64.b64decode(uri.partition(",")[2])
    if uri:
        return (ROOT / unquote(uri)).read_bytes()
    raise ValueError("Image has neither a URI nor a bufferView")


def multiply_matrix(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    return [[sum(a[row][k] * b[k][column] for k in range(4))
             for column in range(4)] for row in range(4)]


def node_matrix(node: dict) -> list[list[float]]:
    if "matrix" in node:
        values = node["matrix"]
        return [[values[column * 4 + row] for column in range(4)]
                for row in range(4)]
    tx, ty, tz = node.get("translation", (0, 0, 0))
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    sx, sy, sz = node.get("scale", (1, 1, 1))
    return [
        [(1 - 2 * (y * y + z * z)) * sx,
         2 * (x * y - z * w) * sy,
         2 * (x * z + y * w) * sz, tx],
        [2 * (x * y + z * w) * sx,
         (1 - 2 * (x * x + z * z)) * sy,
         2 * (y * z - x * w) * sz, ty],
        [2 * (x * z - y * w) * sx,
         2 * (y * z + x * w) * sy,
         (1 - 2 * (x * x + y * y)) * sz, tz],
        [0, 0, 0, 1],
    ]


def collect_mesh_instances(document: dict) -> list[tuple[int, list[list[float]]]]:
    nodes = document.get("nodes", [])
    scenes = document.get("scenes", [])
    if not nodes:
        return [(index, identity_matrix())
                for index in range(len(document.get("meshes", [])))]
    if scenes:
        scene_index = document.get("scene", 0)
        roots = scenes[scene_index].get("nodes", [])
    else:
        children = {child for node in nodes for child in node.get("children", [])}
        roots = [index for index in range(len(nodes)) if index not in children]
    instances = []

    def visit(node_index: int, parent_matrix: list[list[float]]) -> None:
        node = nodes[node_index]
        world_matrix = multiply_matrix(parent_matrix, node_matrix(node))
        if "mesh" in node:
            instances.append((node["mesh"], world_matrix))
        for child in node.get("children", []):
            visit(child, world_matrix)

    identity = identity_matrix()
    for root in roots:
        visit(root, identity)
    if not instances:
        raise ValueError("Active glTF scene contains no mesh instances")
    return instances


def identity_matrix() -> list[list[float]]:
    return [[1.0 if row == column else 0.0 for column in range(4)]
            for row in range(4)]


def transform_point(matrix: list[list[float]], point: tuple) -> tuple[float, float, float]:
    x, y, z = point[:3]
    result = [matrix[row][0] * x + matrix[row][1] * y +
              matrix[row][2] * z + matrix[row][3] for row in range(4)]
    if abs(result[3]) < 1.0e-12:
        raise ValueError("Mesh node transform produced a zero homogeneous coordinate")
    return tuple(value / result[3] for value in result[:3])


def transform_normal(matrix: list[list[float]], normal: tuple) -> tuple[float, float, float]:
    x, y, z = normal[:3]
    result = [matrix[row][0] * x + matrix[row][1] * y + matrix[row][2] * z
              for row in range(3)]
    length = sum(value * value for value in result) ** 0.5
    if length <= 1.0e-12:
        raise ValueError("Mesh node transform produced a zero normal")
    return tuple(value / length for value in result)


def texture_image_index(document: dict, texture_info: dict | None) -> int | None:
    if not texture_info:
        return None
    if texture_info.get("texCoord", 0) != 0:
        raise ValueError("OBJ fixtures currently preserve only TEXCOORD_0")
    texture = document["textures"][texture_info["index"]]
    if "source" not in texture:
        raise ValueError("Texture source is not a core glTF image")
    return texture["source"]


def material_records(document: dict, binary: bytes, output_dir: Path,
                     stem: str) -> tuple[list[dict], list[dict]]:
    images = []
    image_paths = []
    for index, image in enumerate(document.get("images", [])):
        mime_type = image.get("mimeType", "")
        suffix = {"image/png": ".png", "image/jpeg": ".jpg"}.get(mime_type)
        if suffix is None and "uri" in image:
            suffix = Path(unquote(image["uri"])).suffix.lower()
        if suffix not in (".png", ".jpg", ".jpeg"):
            raise ValueError(f"Unsupported image type: {mime_type}")
        relative_path = f"{stem}_image_{index}{suffix}"
        content = image_bytes(document, binary, image)
        (output_dir / relative_path).write_bytes(content)
        image_paths.append(relative_path)
        images.append({"file": relative_path, "bytes": len(content),
                       "sha256": sha256(content)})

    materials = []
    for index, material in enumerate(document.get("materials", [])):
        pbr = material.get("pbrMetallicRoughness", {})
        base_color = pbr.get("baseColorFactor", (1, 1, 1, 1))
        name = material.get("name") or f"Material{index}"
        record = {
            "name": name,
            "baseColor": base_color,
            "metallic": pbr.get("metallicFactor", 1.0),
            "roughness": pbr.get("roughnessFactor", 1.0),
            "baseColorImage": texture_image_index(
                document, pbr.get("baseColorTexture")),
            "metallicRoughnessImage": texture_image_index(
                document, pbr.get("metallicRoughnessTexture")),
            "normalImage": texture_image_index(
                document, material.get("normalTexture")),
            "emissionImage": texture_image_index(
                document, material.get("emissiveTexture")),
            "imagePaths": image_paths,
        }
        materials.append(record)
    return materials, images


def write_mtl(path: Path, materials: list[dict]) -> None:
    lines = []
    for material in materials:
        lines.extend((
            f"newmtl {material['name']}",
            "Kd " + " ".join(f"{channel:.7g}" for channel in material["baseColor"][:3]),
            f"d {material['baseColor'][3]:.7g}",
            f"Pm {material['metallic']:.7g}",
            f"Pr {material['roughness']:.7g}",
        ))
        paths = material["imagePaths"]
        for field, directive in (
            ("baseColorImage", "map_Kd"),
            ("metallicRoughnessImage", "map_Pr"),
            ("normalImage", "norm"),
            ("emissionImage", "map_Ke"),
        ):
            image_index = material[field]
            if image_index is not None:
                lines.append(f"{directive} {paths[image_index]}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def simplify_indices(simplifier, positions: list[tuple], indices: list[int],
                     index_ratio: float) -> tuple[list[int], float]:
    vertex_positions = (ctypes.c_float * (len(positions) * 3))(
        *(value for position in positions for value in position[:3]))
    source_indices = (ctypes.c_uint32 * len(indices))(*indices)
    destination = (ctypes.c_uint32 * len(indices))()
    target_count = max(3, int(len(indices) * index_ratio))
    target_count -= target_count % 3
    result_error = ctypes.c_float()
    result_count = simplifier(
        destination,
        source_indices,
        len(indices),
        vertex_positions,
        len(positions),
        3 * ctypes.sizeof(ctypes.c_float),
        target_count,
        0.01,
        1,
        ctypes.byref(result_error),
    )
    if result_count < 3 or result_count % 3:
        raise ValueError("meshoptimizer returned an invalid triangle index count")
    return list(destination[:result_count]), float(result_error.value)


def write_obj(document: dict, binary: bytes, output_dir: Path,
              stem: str, materials: list[dict],
              mesh_instances: list[tuple[int, list[list[float]]]],
              simplifier=None, simplify_ratio: float = 1.0) -> tuple[int, dict]:
    obj_path = output_dir / f"{stem}.obj"
    triangle_count = 0
    simplification = {"sourceTriangles": 0, "outputTriangles": 0,
                      "maximumError": 0.0}
    vertex_base = 1
    lines = [f"mtllib {stem}.mtl"]
    with obj_path.open("w", encoding="utf-8", newline="\n") as output:
        output.write(lines[0] + "\n")
        for instance_index, (mesh_index, world_matrix) in enumerate(mesh_instances):
            mesh = document["meshes"][mesh_index]
            for primitive_index, primitive in enumerate(mesh.get("primitives", [])):
                if primitive.get("mode", 4) != 4:
                    raise ValueError("Only triangle-list primitives are supported")
                attributes = primitive["attributes"]
                positions = accessor_values(
                    document, binary, attributes["POSITION"])
                normals = accessor_values(
                    document, binary, attributes["NORMAL"])
                uvs = accessor_values(
                    document, binary, attributes["TEXCOORD_0"])
                if not (len(positions) == len(normals) == len(uvs)):
                    raise ValueError("Position, normal, and UV accessors must align")

                output.write(f"\no {stem}_{instance_index}_{primitive_index}\n")
                material_index = primitive.get("material", 0)
                if materials:
                    if material_index >= len(materials):
                        raise ValueError("Primitive refers to a missing material")
                    output.write(f"usemtl {materials[material_index]['name']}\n")

                if "indices" in primitive:
                    indices = [value[0] for value in accessor_values(
                        document, binary, primitive["indices"])]
                else:
                    indices = list(range(len(positions)))
                if len(indices) % 3:
                    raise ValueError("Triangle index count must be divisible by three")
                source_triangle_count = len(indices) // 3
                simplification["sourceTriangles"] += source_triangle_count
                if simplifier and source_triangle_count > 1000:
                    indices, result_error = simplify_indices(
                        simplifier, positions, indices, simplify_ratio)
                    simplification["maximumError"] = max(
                        simplification["maximumError"], result_error)
                simplification["outputTriangles"] += len(indices) // 3
                triangle_count += len(indices) // 3
                referenced_vertices = sorted(set(indices))
                remapped_indices = {
                    source_index: compact_index
                    for compact_index, source_index in enumerate(referenced_vertices)
                }
                positions = [positions[index] for index in referenced_vertices]
                normals = [normals[index] for index in referenced_vertices]
                uvs = [uvs[index] for index in referenced_vertices]
                for position in positions:
                    transformed = transform_point(world_matrix, position)
                    output.write("v " + " ".join(
                        f"{value:.7g}" for value in transformed) + "\n")
                for uv in uvs:
                    output.write("vt " + " ".join(
                        f"{value:.7g}" for value in uv) + "\n")
                for normal in normals:
                    transformed = transform_normal(world_matrix, normal)
                    output.write("vn " + " ".join(
                        f"{value:.7g}" for value in transformed) + "\n")
                for offset in range(0, len(indices), 3):
                    corners = []
                    for local_index in indices[offset:offset + 3]:
                        if local_index not in remapped_indices:
                            raise ValueError("Triangle index is out of range")
                        source_index = vertex_base + remapped_indices[local_index]
                        corners.append(f"{source_index}/{source_index}/{source_index}")
                    output.write("f " + " ".join(corners) + "\n")
                vertex_base += len(positions)
    return triangle_count, simplification


def convert_model(name: str, source: dict, simplifier=None,
                  simplify_ratio: float = 1.0) -> dict:
    source_path = ROOT / source["filename"]
    source_data = source_path.read_bytes()
    source_hash = sha256(source_data)
    if source_hash != source["sha256"]:
        raise ValueError(f"Pinned source hash mismatch for {source_path.name}")
    document, binary = read_glb(source_path)
    mesh_instances = collect_mesh_instances(document)

    output_dir = OUTPUT_ROOT / name
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = name
    materials, images = material_records(document, binary, output_dir, stem)
    write_mtl(output_dir / f"{stem}.mtl", materials)
    triangles, simplification = write_obj(
        document, binary, output_dir, stem, materials, mesh_instances,
        simplifier=simplifier if name == "MetalRoughSpheres" else None,
        simplify_ratio=simplify_ratio)

    files = []
    for path in sorted(output_dir.iterdir()):
        if path.is_file():
            content = path.read_bytes()
            files.append({"file": path.name, "bytes": len(content),
                          "sha256": sha256(content)})
    return {
        "source": source_path.name,
        "sourceSha256": source_hash,
        "license": source["license"],
        "triangles": triangles,
        "simplification": simplification,
        "images": images,
        "files": files,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--meshoptimizer-dll", required=True,
        help="Path to the meshoptimizer DLL from the configured Artifact build tree")
    parser.add_argument(
        "--target-index-ratio", type=float, default=0.05,
        help="Target index-count ratio for MetalRoughSpheres (default: 0.05)")
    args = parser.parse_args()
    if not 0.0 < args.target_index_ratio <= 1.0:
        parser.error("--target-index-ratio must be in (0, 1]")
    meshoptimizer = ctypes.CDLL(str(Path(args.meshoptimizer_dll).resolve()))
    simplifier = meshoptimizer.meshopt_simplify
    simplifier.argtypes = [
        ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_size_t, ctypes.POINTER(ctypes.c_float), ctypes.c_size_t,
        ctypes.c_size_t, ctypes.c_size_t, ctypes.c_float, ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_float),
    ]
    simplifier.restype = ctypes.c_size_t
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    assets = {name: convert_model(name, source, simplifier,
                                  args.target_index_ratio)
              for name, source in SOURCES.items()}
    manifest = {
        "generated": date.today().isoformat(),
        "converter": "convert_glb_to_obj.py",
        "conversion": "Active-scene transforms are applied and embedded images are extracted. Metal-Rough Spheres is simplified with meshoptimizer, locking borders, to the configured index-count ratio and 0.01 target error.",
        "assets": assets,
    }
    manifest_path = ROOT / "asset_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(manifest_path)
    for name, asset in assets.items():
        obj = next(item for item in asset["files"] if item["file"].endswith(".obj"))
        print(f"{name}: {asset['triangles']:,} triangles, "
              f"OBJ {obj['bytes']:,} bytes, SHA-256 {obj['sha256']}")


if __name__ == "__main__":
    main()
