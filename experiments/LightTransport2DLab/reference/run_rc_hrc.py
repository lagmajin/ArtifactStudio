"""Phase 2/3 実験ドライバ: Brute-force vs RC簡略版 vs HRC-lite（Sparse含む）.

実行例:
  python run_rc_hrc.py --size 64 --output ../captures/phase2

生成物は captures/ 配下（Git管理しない）。メトリクス要約は PHASE2_RC_HRC_RESULTS.md に転記する。
CPU時間は参照実装の参考値であり、GPU性能の根拠にしない。
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from rc_hrc import (
    CascadeConfig,
    Field,
    brute_render,
    build_cascades,
    build_hr_cache,
    compare_grids,
    hrc_render,
    rc_render,
)

Vec3 = tuple[float, float, float]


def write_ppm(path: Path, grid: list[list[Vec3]], exposure: float = 0.35) -> None:
    h = len(grid)
    w = len(grid[0])
    data = bytearray()
    for row in grid:
        for px in row:
            for c in px:
                v = c * exposure
                v = v / (1.0 + v) if v > 0.0 else 0.0
                data.append(max(0, min(255, round(v * 255.0))))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(f"P6\n{w} {h}\n255\n".encode("ascii") + bytes(data))


def build_scenes(size: int) -> dict[str, Field]:
    s = size / 64.0

    def pt(v: float) -> int:
        return round(v * s)

    scenes: dict[str, Field] = {}

    f = Field(size, size)
    f.set_disk(14 * s, 32 * s, 9 * s, (6.0, 6.0, 6.0))
    f.set_rect_sigma(pt(40), pt(41), 0, size - 1, (30.0, 30.0, 30.0),
                     exclude=(pt(40), pt(41), pt(28), pt(36)))
    scenes["doorway_wall"] = f

    f = Field(size, size)
    f.set_disk(14 * s, 16 * s, 8 * s, (6.0, 0.5, 0.5))
    f.set_disk(50 * s, 48 * s, 8 * s, (0.5, 0.5, 6.0))
    f.set_rect_sigma(pt(28), pt(36), pt(24), pt(40), (25.0, 25.0, 25.0))
    scenes["two_color_occluder"] = f

    f = Field(size, size)
    f.set_disk(10 * s, 32 * s, 8 * s, (6.0, 6.0, 6.0))
    f.set_rect_sigma(pt(26), pt(33), 0, size - 1, (0.35, 0.03, 0.03))
    scenes["absorbing_band"] = f
    return scenes


def timed(fn):
    t0 = time.perf_counter()
    out = fn()
    return out, time.perf_counter() - t0


def main() -> None:
    ap = argparse.ArgumentParser(description="Phase 2/3 RC/HRC 参照実験")
    ap.add_argument("--size", type=int, default=64)
    ap.add_argument("--output", type=str, default="../captures/phase2")
    ap.add_argument("--k-dirs", type=int, default=32)
    ap.add_argument("--r-max", type=float, default=96.0)
    args = ap.parse_args()

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes = build_scenes(args.size)
    results: dict[str, dict] = {}

    cfgs = {
        "rc_a0_32": CascadeConfig(s0=2, a0=32, cascades=4, ell_factor=4.0),
        "rc_a0_16": CascadeConfig(s0=2, a0=16, cascades=4, ell_factor=4.0),
    }

    for name, field in scenes.items():
        entry: dict = {}

        brute, t_brute = timed(lambda: brute_render(field, args.k_dirs, args.r_max))
        entry["brute"] = {**brute[1], "cpu_seconds": t_brute}
        write_ppm(out_dir / f"{name}__brute.ppm", brute[0])
        print(f"[{name}] brute evals={brute[1]['segment_evals']} cpu={t_brute:.2f}s")

        for cfg_name, cfg in cfgs.items():
            def run_rc(cfg=cfg):
                cascades = build_cascades(field, cfg)
                return rc_render(field, cascades)

            (rc_img, rc_stats), t_rc = timed(run_rc)
            entry[cfg_name] = {
                "metrics_vs_brute": compare_grids(brute[0], rc_img),
                **rc_stats,
                "cpu_seconds": t_rc,
            }
            m = entry[cfg_name]["metrics_vs_brute"]
            print(f"[{name}] {cfg_name} RMSE={m['rmse']:.6g} PSNR={m['psnr_db_vs_peak']:.2f}dB "
                  f"intervals={rc_stats['stored_intervals']} evals={rc_stats['segment_evals']} cpu={t_rc:.2f}s")
            write_ppm(out_dir / f"{name}__{cfg_name}.ppm", rc_img)

        seg_len = 8.0

        def run_hrc(eps: float):
            cache = build_hr_cache(field, args.k_dirs, seg_len)
            img, stats = hrc_render(field, cache, args.r_max, abs_eps=eps)
            return img, stats

        (hrc_img, hrc_stats), t_hrc = timed(lambda: run_hrc(0.0))
        entry["hrc_lite"] = {
            "metrics_vs_brute": compare_grids(brute[0], hrc_img),
            **hrc_stats,
            "cpu_seconds": t_hrc,
        }
        m = entry["hrc_lite"]["metrics_vs_brute"]
        print(f"[{name}] hrc_lite RMSE={m['rmse']:.6g} PSNR={m['psnr_db_vs_peak']:.2f}dB "
              f"cache_evals={hrc_stats['cache_evals']} hops={hrc_stats['hops_combined']} cpu={t_hrc:.2f}s")
        write_ppm(out_dir / f"{name}__hrc_lite.ppm", hrc_img)

        for eps in (1e-2, 3e-2):
            (sp_img, sp_stats), t_sp = timed(lambda eps=eps: run_hrc(eps))
            key = f"hrc_sparse_eps{eps:g}"
            entry[key] = {
                "metrics_vs_brute": compare_grids(brute[0], sp_img),
                "metrics_vs_hrc_dense": compare_grids(hrc_img, sp_img),
                **sp_stats,
                "cpu_seconds": t_sp,
            }
            total_hops = sp_stats["hops_combined"] + sp_stats["hops_skipped"]
            print(f"[{name}] {key} RMSE={entry[key]['metrics_vs_brute']['rmse']:.6g} "
                  f"skipped={sp_stats['hops_skipped']}/{total_hops}")

        results[name] = entry

    metrics_path = out_dir / "metrics.json"
    metrics_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {metrics_path}")


if __name__ == "__main__":
    main()
