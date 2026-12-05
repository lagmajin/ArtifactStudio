"""Generate deterministic, license-free studio HDRI and PBR mesh fixtures."""

from __future__ import annotations

import hashlib
import json
import math
import struct
import zlib
from pathlib import Path


ROOT = Path(__file__).resolve().parent / "fixtures"


def write_chunk(stream, kind: bytes, data: bytes) -> None:
    stream.write(struct.pack(">I", len(data)))
    stream.write(kind)
    stream.write(data)
    stream.write(struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def write_png(path: Path, width: int, height: int, pixel) -> None:
    data = bytearray()
    for y in range(height):
        data.append(0)
        for x in range(width):
            data.extend(pixel(x, y))
    with path.open("wb") as stream:
        stream.write(b"\x89PNG\r\n\x1a\n")
        write_chunk(stream, b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        write_chunk(stream, b"IDAT", zlib.compress(bytes(data), 9))
        write_chunk(stream, b"IEND", b"")


def normalize(vector: tuple[float, float, float]) -> tuple[float, float, float]:
    length = math.sqrt(sum(component * component for component in vector))
    return tuple(component / length for component in vector)


def cross(a: tuple[float, float, float], b: tuple[float, float, float]):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def trefoil_sample(t: float):
    p, q, radius = 2.0, 3.0, 0.64
    cp, sp = math.cos(p * t), math.sin(p * t)
    cq, sq = math.cos(q * t), math.sin(q * t)
    ring = 2.0 + cq
    point = (radius * ring * cp, radius * ring * sp, radius * sq)
    tangent = normalize((radius * (-q * sq * cp - p * ring * sp),
                         radius * (-q * sq * sp + p * ring * cp),
                         radius * q * cq))
    reference = (0.0, 0.0, 1.0)
    if abs(sum(tangent[i] * reference[i] for i in range(3))) > 0.92:
        reference = (0.0, 1.0, 0.0)
    normal = normalize(cross(tangent, reference))
    binormal = normalize(cross(tangent, normal))
    return point, normal, binormal


def write_trefoil(path: Path) -> None:
    longitudinal, radial, tube_radius = 192, 24, 0.29
    vertices = []
    normals = []
    uvs = []
    for i in range(longitudinal):
        t = 2.0 * math.pi * i / longitudinal
        center, frame_n, frame_b = trefoil_sample(t)
        for j in range(radial):
            phi = 2.0 * math.pi * j / radial
            c, s = math.cos(phi), math.sin(phi)
            n = tuple(frame_n[k] * c + frame_b[k] * s for k in range(3))
            vertices.append(tuple(center[k] + tube_radius * n[k] for k in range(3)))
            normals.append(n)
            uvs.append((i / longitudinal, j / radial))

    with path.open("w", encoding="ascii", newline="\n") as stream:
        stream.write("# Deterministic 192 x 24 smooth trefoil-knot test mesh.\n")
        stream.write("o Studio_Trefoil\n")
        for v in vertices:
            stream.write("v %.7f %.7f %.7f\n" % v)
        for uv in uvs:
            stream.write("vt %.7f %.7f\n" % uv)
        for n in normals:
            stream.write("vn %.7f %.7f %.7f\n" % n)
        for i in range(longitudinal):
            next_i = (i + 1) % longitudinal
            for j in range(radial):
                next_j = (j + 1) % radial
                a = i * radial + j + 1
                d = i * radial + next_j + 1
                c = next_i * radial + next_j + 1
                b = next_i * radial + j + 1
                stream.write(f"f {a}/{a}/{a} {d}/{d}/{d} {c}/{c}/{c} {b}/{b}/{b}\n")


def encode_channel(values: list[int]) -> bytes:
    result = bytearray()
    index = 0
    while index < len(values):
        run = 1
        while index + run < len(values) and values[index + run] == values[index] and run < 127:
            run += 1
        if run >= 4:
            result.extend((128 + run, values[index]))
            index += run
            continue
        start = index
        index += run
        while index < len(values) and index - start < 127:
            next_run = 1
            while index + next_run < len(values) and values[index + next_run] == values[index] and next_run < 4:
                next_run += 1
            if next_run >= 4:
                break
            index += next_run
        literal = values[start:index]
        result.append(len(literal))
        result.extend(literal)
    return bytes(result)


def to_rgbe(rgb: tuple[float, float, float]) -> tuple[int, int, int, int]:
    maximum = max(rgb)
    if maximum < 1.0e-32:
        return (0, 0, 0, 0)
    mantissa, exponent = math.frexp(maximum)
    scale = mantissa * 256.0 / maximum
    return tuple(max(0, min(255, int(component * scale))) for component in rgb) + (exponent + 128,)


def write_hdr(path: Path) -> None:
    width, height = 256, 128
    scanlines = []
    for y in range(height):
        row = []
        v = (y + 0.5) / height
        elevation = (0.5 - v) * math.pi
        sky = max(0.0, math.sin(elevation))
        horizon = math.exp(-((v - 0.54) / 0.22) ** 2)
        for x in range(width):
            u = (x + 0.5) / width
            base = [0.035 + 0.10 * sky + 0.045 * horizon,
                    0.045 + 0.15 * sky + 0.040 * horizon,
                    0.075 + 0.28 * sky + 0.025 * horizon]
            for center_u, center_v, wu, wv, color, power in (
                (0.19, 0.36, 0.045, 0.16, (1.0, 0.70, 0.40), 28.0),
                (0.69, 0.31, 0.075, 0.12, (0.46, 0.72, 1.0), 18.0),
                (0.91, 0.47, 0.025, 0.23, (1.0, 0.92, 0.72), 12.0),
            ):
                du = abs(u - center_u)
                du = min(du, 1.0 - du)
                softbox = math.exp(-((du / wu) ** 8) - ((v - center_v) / wv) ** 8)
                for channel in range(3):
                    base[channel] += power * softbox * color[channel]
            row.append(to_rgbe(tuple(base)))
        scanlines.append(row)

    with path.open("wb") as stream:
        stream.write(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 128 +X 256\n")
        for row in scanlines:
            stream.write(bytes((2, 2, width >> 8, width & 255)))
            for channel in range(4):
                stream.write(encode_channel([pixel[channel] for pixel in row]))


def make_material_maps() -> None:
    size = 256

    def albedo(x: int, y: int) -> bytes:
        u, v = x / size, y / size
        weave = math.sin((u * 22.0 + math.sin(v * 8.0) * 0.6) * math.tau)
        crosshatch = math.sin((v * 26.0 + math.sin(u * 5.0) * 0.4) * math.tau)
        patina = max(0.0, math.sin((u * 5.0 + v * 3.0 + 0.17 * weave) * math.tau) - 0.73)
        shade = max(0.68, min(1.18, 0.93 + 0.10 * weave * crosshatch))
        copper = (178.0 * shade, 79.0 * shade, 39.0 * shade)
        teal = (32.0, 133.0, 124.0)
        mix = min(0.78, patina * 1.25)
        return bytes((*[int(copper[i] * (1.0 - mix) + teal[i] * mix) for i in range(3)], 255))

    def metallic_roughness(x: int, y: int) -> bytes:
        grain = math.sin(x * 0.17 + math.sin(y * 0.11)) * math.sin(y * 0.23)
        roughness = int(max(20, min(110, 54 + grain * 22)))
        metalness = int(max(210, min(255, 238 + grain * 10)))
        return bytes((0, roughness, metalness, 255))

    def normal(x: int, y: int) -> bytes:
        nx = 128 + int(11 * math.sin(x * 0.095) * math.cos(y * 0.065))
        ny = 128 + int(13 * math.cos(y * 0.11) * math.sin(x * 0.055))
        return bytes((nx, ny, 252, 255))

    write_png(ROOT / "trefoil_albedo.png", size, size, albedo)
    write_png(ROOT / "trefoil_metallic_roughness.png", size, size, metallic_roughness)
    write_png(ROOT / "trefoil_normal.png", size, size, normal)


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    write_trefoil(ROOT / "studio_trefoil.obj")
    write_hdr(ROOT / "studio_softboxes.hdr")
    make_material_maps()
    generated = [path for path in sorted(ROOT.iterdir())
                 if path.is_file() and path.name != "fixture_manifest.json"]
    manifest = {
        "generated_on": "2026-12-05",
        "generator": "experiments/CompositionViewportRayTracing/generate_fixtures.py",
        "provenance": "Synthetic deterministic test assets; no external models or images.",
        "assets": [
            {
                "path": path.name,
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
            for path in generated
        ],
    }
    (ROOT / "fixture_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    for entry in manifest["assets"]:
        print(f"{entry['path']} {entry['bytes']} bytes sha256={entry['sha256']}")


if __name__ == "__main__":
    main()
