"""参照シーン生成と指標集計（純Python標準ライブラリのみ）.

実行例:
  python run_reference.py --size 96 --output ../captures/reference

生成物 (PPM画像と metrics.json) は captures/ 配下に置き、Git管理しない。
PPMは表示用に Reinhard x/(1+x) でトーンマップ済み。測定は線形HDRで行う。
本スクリプトの実行時間はCPU参照実装の参考値であり、GPU性能の根拠にしない。
"""
from __future__ import annotations

import argparse
import json
import math
import random
import time
from pathlib import Path

from light_transport import (
    march_segments,
    point_light_contribution,
    prefix_scan,
    sequential_reduce,
    tree_reduce,
    truncated_sequential,
    vdist_inf,
)

Vec3 = tuple[float, float, float]
Grid = list[list[Vec3]]  # sigma[y][x]


def blank_grid(w: int, h: int, value: Vec3) -> Grid:
    return [[value for _ in range(w)] for _ in range(h)]


def fill_rect(grid: Grid, x0: int, x1: int, y0: int, y1: int, value: Vec3) -> None:
    h = len(grid)
    w = len(grid[0])
    for y in range(max(0, y0), min(h, y1 + 1)):
        for x in range(max(0, x0), min(w, x1 + 1)):
            grid[y][x] = value


def nearest_sampler(grid: Grid):
    h = len(grid)
    w = len(grid[0])

    def sample(pos: tuple[float, float]) -> Vec3:
        x = min(w - 1, max(0, round(pos[0])))
        y = min(h - 1, max(0, round(pos[1])))
        return grid[y][x]

    return sample


def render_direct(size: int, sigma: Grid, lights: list[tuple[tuple[float, float], Vec3]],
                  falloff: float, step: float = 0.5) -> Grid:
    """各ピクセルで点光源からの直接寄与を合算する離散参照モデル。"""
    h = len(sigma)
    w = len(sigma[0])
    sigma_fn = nearest_sampler(sigma)
    out: Grid = [[(0.0, 0.0, 0.0) for _ in range(w)] for _ in range(h)]
    albedo = (0.8, 0.8, 0.8)
    for y in range(h):
        for x in range(w):
            r = g = b = 0.0
            for pos, intensity in lights:
                c = point_light_contribution((x, y), pos, intensity, sigma_fn,
                                             falloff, albedo=albedo, step=step)
                r += c[0]
                g += c[1]
                b += c[2]
            out[y][x] = (r, g, b)
    return out


def grid_stats(grid: Grid) -> dict:
    vals = [c for row in grid for px in row for c in px]
    finite = sum(1 for v in vals if math.isfinite(v))
    return {
        "mean": sum(vals) / len(vals),
        "max": max(vals),
        "energy_sum": sum(vals),
        "nonfinite": len(vals) - finite,
    }


def region_mean(grid: Grid, x0: int, x1: int, y0: int, y1: int) -> Vec3:
    sr = sg = sb = 0.0
    n = 0
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            px = grid[y][x]
            sr += px[0]
            sg += px[1]
            sb += px[2]
            n += 1
    return (sr / n, sg / n, sb / n)


def write_ppm(path: Path, grid: Grid) -> None:
    """表示用PPM (P6)。Reinhardトーンマップ済み（測定用ではない）。"""
    h = len(grid)
    w = len(grid[0])
    data = bytearray()
    for row in grid:
        for px in row:
            for c in px:
                v = c / (1.0 + c) if c > 0.0 else 0.0
                data.append(max(0, min(255, round(v * 255.0))))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(f"P6\n{w} {h}\n255\n".encode("ascii") + bytes(data))


def interval_equivalence_check() -> dict:
    """解析場サンプルでの逐次/木/scan等価性と切断誤差の実測。"""
    rng = random.Random(20261214)

    def sample_fn(pos: tuple[float, float]):
        x, y = pos
        source = (
            1.0 + 0.5 * math.sin(0.11 * x) * math.cos(0.07 * y),
            1.2 + 0.4 * math.cos(0.05 * x + 0.09 * y),
            0.8 + 0.3 * math.sin(0.13 * y),
        )
        sigma = (
            0.15 + 0.10 * (1.0 + math.sin(0.09 * x)),
            0.25 + 0.15 * (1.0 + math.cos(0.06 * y)),
            0.05 + 0.05 * (1.0 + math.sin(0.05 * (x + y))),
        )
        return source, sigma

    max_tree_err = 0.0
    max_scan_err = 0.0
    worst_trunc_err = 0.0
    worst_trunc_bound = 0.0
    rays = 128
    for _ in range(rays):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        direction = (math.cos(ang), math.sin(ang))
        origin = (rng.uniform(0, 200), rng.uniform(0, 200))
        segs = march_segments(sample_fn, origin, direction, max_dist=120.0, step=0.5)
        seq = sequential_reduce(segs)
        tree = tree_reduce(segs)
        max_tree_err = max(max_tree_err, vdist_inf(seq.L, tree.L), vdist_inf(seq.T, tree.T))
        scan_last = prefix_scan(segs)[-1]
        max_scan_err = max(max_scan_err, vdist_inf(seq.L, scan_last.L), vdist_inf(seq.T, scan_last.T))
        # 切断: source_bound=2.0 (source最大値を上回る安全側)、eps=1e-3
        cut, used = truncated_sequential(segs, source_bound=2.0, abs_eps=1e-3)
        err = vdist_inf(seq.L, cut.L)
        if used < len(segs):
            worst_trunc_err = max(worst_trunc_err, err)
            worst_trunc_bound = max(worst_trunc_bound, 1e-3)
    return {
        "rays": rays,
        "segments_per_ray": len(segs),
        "max_sequential_vs_tree_err": max_tree_err,
        "max_sequential_vs_scan_err": max_scan_err,
        "truncation_eps_abs": 1e-3,
        "truncation_worst_observed_err": worst_trunc_err,
        "truncation_within_bound": worst_trunc_err <= 1e-3,
    }


def build_scenes(size: int):
    w = h = size
    s = size / 96.0  # 96px基準で定義した座標のスケール

    def pt(x: float, y: float) -> tuple[float, float]:
        return (x * s, y * s)

    def rect(sigma: Grid, x0: float, x1: float, y0: float, y1: float, value: Vec3) -> None:
        fill_rect(sigma, round(x0 * s), round(x1 * s), round(y0 * s), round(y1 * s), value)

    scenes: dict[str, dict] = {}

    # 1) 細い壁の影
    sigma = blank_grid(w, h, (0.0, 0.0, 0.0))
    rect(sigma, 58, 59, 6, 90, (30.0, 30.0, 30.0))
    scenes["wall_shadow"] = {
        "sigma": sigma,
        "lights": [(pt(20, 48), (30.0, 30.0, 30.0))],
        "falloff": 24.0 * s,
        "shadow_region": (round(64 * s), round(90 * s), round(20 * s), round(76 * s)),
        # 照射領域 = 壁より手前（光源と壁の間）。壁の裏側ではない。
        "lit_region": (round(30 * s), round(50 * s), round(36 * s), round(60 * s)),
    }

    # 2) 2色光源
    sigma = blank_grid(w, h, (0.0, 0.0, 0.0))
    scenes["two_color"] = {
        "sigma": sigma,
        "lights": [(pt(24, 32), (40.0, 4.0, 4.0)), (pt(72, 64), (4.0, 6.0, 40.0))],
        "falloff": 24.0 * s,
    }

    # 3) 色吸収スラブ（赤のsigmaが大きい -> 通過後はシアン寄り）
    sigma = blank_grid(w, h, (0.0, 0.0, 0.0))
    rect(sigma, 44, 55, 0, 95, (0.25, 0.02, 0.02))
    scenes["absorbing_slab"] = {
        "sigma": sigma,
        "lights": [(pt(16, 48), (30.0, 30.0, 30.0))],
        "falloff": 24.0 * s,
        "after_slab_region": (round(64 * s), round(88 * s), round(36 * s), round(60 * s)),
        "before_slab_region": (round(20 * s), round(36 * s), round(36 * s), round(60 * s)),
    }

    # 4) 1px光源＋対角1px壁
    sigma = blank_grid(w, h, (0.0, 0.0, 0.0))
    for i in range(30, 66):
        x = round(i * s)
        y = round((96 - i) * s * 0.5 + 12 * s)
        if 0 <= x < w and 0 <= y < h:
            sigma[y][x] = (30.0, 30.0, 30.0)
    scenes["pixel_source"] = {
        "sigma": sigma,
        "lights": [(pt(48, 48), (60.0, 60.0, 60.0))],
        "falloff": 16.0 * s,
    }

    # 5) 移動遮蔽物（2フレーム分を個別シーンとして返す）
    for tag, bx in (("moving_occluder_a", 44), ("moving_occluder_b", 60)):
        sigma = blank_grid(w, h, (0.0, 0.0, 0.0))
        rect(sigma, bx, bx + 11, 30, 66, (30.0, 30.0, 30.0))
        scenes[tag] = {
            "sigma": sigma,
            "lights": [(pt(16, 48), (30.0, 30.0, 30.0))],
            "falloff": 24.0 * s,
        }
    return scenes


def frame_diff(a: Grid, b: Grid) -> dict:
    total = 0.0
    n = 0
    mx = 0.0
    for y in range(len(a)):
        for x in range(len(a[0])):
            for c in range(3):
                d = abs(a[y][x][c] - b[y][x][c])
                total += d
                n += 1
                mx = max(mx, d)
    return {"mae": total / n, "max_abs": mx}


def main() -> None:
    ap = argparse.ArgumentParser(description="2D光輸送 参照シーン生成と指標集計")
    ap.add_argument("--size", type=int, default=96)
    ap.add_argument("--output", type=str, default="captures/reference")
    args = ap.parse_args()

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes = build_scenes(args.size)

    results: dict[str, dict] = {}
    rendered: dict[str, Grid] = {}
    for name, scene in scenes.items():
        t0 = time.perf_counter()
        img = render_direct(args.size, scene["sigma"], scene["lights"], scene["falloff"])
        elapsed = time.perf_counter() - t0
        rendered[name] = img
        entry: dict = {
            "stats": grid_stats(img),
            "cpu_seconds_reference_only": elapsed,
        }
        if "shadow_region" in scene:
            x0, x1, y0, y1 = scene["shadow_region"]
            entry["shadow_region_mean"] = region_mean(img, x0, x1, y0, y1)
            x0, x1, y0, y1 = scene["lit_region"]
            entry["lit_region_mean"] = region_mean(img, x0, x1, y0, y1)
        if "after_slab_region" in scene:
            x0, x1, y0, y1 = scene["after_slab_region"]
            entry["after_slab_mean"] = region_mean(img, x0, x1, y0, y1)
            x0, x1, y0, y1 = scene["before_slab_region"]
            entry["before_slab_mean"] = region_mean(img, x0, x1, y0, y1)
        results[name] = entry
        write_ppm(out_dir / f"{name}.ppm", img)
        print(f"{name}: mean={entry['stats']['mean']:.6g} max={entry['stats']['max']:.6g} "
              f"nonfinite={entry['stats']['nonfinite']} cpu={elapsed:.3f}s")

    if "moving_occluder_a" in rendered and "moving_occluder_b" in rendered:
        results["moving_occluder_frame_diff"] = frame_diff(
            rendered["moving_occluder_a"], rendered["moving_occluder_b"])
        print(f"moving_occluder_frame_diff: {results['moving_occluder_frame_diff']}")

    results["interval_equivalence"] = interval_equivalence_check()
    print(f"interval_equivalence: {results['interval_equivalence']}")

    metrics_path = out_dir / "metrics.json"
    metrics_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {metrics_path} and PPM images to {out_dir}")


if __name__ == "__main__":
    main()
