"""Phase 2/3 プロトタイプの単体検証。実行: python test_rc_hrc.py"""
import math
import unittest

from rc_hrc import (
    Field,
    CascadeConfig,
    brute_render,
    build_cascades,
    build_hr_cache,
    compare_grids,
    direction_set,
    hrc_ray,
    march,
    nearest_bin,
    rc_render,
)


def make_scene(w: int = 32, h: int = 32) -> Field:
    f = Field(w, h)
    f.set_disk(8, 16, 5, (6.0, 6.0, 6.0))
    f.set_rect_sigma(20, 21, 0, h - 1, (30.0, 30.0, 30.0), exclude=(20, 21, 14, 18))
    return f


class TestRCHRC(unittest.TestCase):
    def test_nearest_bin_wraps(self) -> None:
        self.assertEqual(nearest_bin(0.0, 8), 0)
        self.assertEqual(nearest_bin(2 * math.pi - 1e-9, 8), 0)
        self.assertEqual(nearest_bin(math.pi, 8), 4)

    def test_emission_without_absorption(self) -> None:
        """sigma=0 の発光区間は L=j*ds になる（S·(1-T) モデルの極限）。"""
        f = Field(32, 8)
        for i in range(32 * 8):
            f.source[i] = (2.0, 1.0, 0.5)
        lum, trans, _ev = march(f, 0.0, 4.0, 1.0, 0.0, 10.0)
        for c, expect in enumerate((20.0, 10.0, 5.0)):
            self.assertAlmostEqual(lum[c], expect, places=9)
            self.assertAlmostEqual(trans[c], 1.0, places=12)

    def test_empty_field_is_black(self) -> None:
        f = Field(16, 16)
        img, _stats = brute_render(f, k_dirs=8, r_max=16.0)
        for row in img:
            for px in row:
                self.assertEqual(px, (0.0, 0.0, 0.0))

    def test_hrc_hop_combination_matches_brute_ray(self) -> None:
        """同一レイを短区間ホップ結合すると直接行進と一致する（結合則の帰結）。"""
        f = make_scene()
        dirs = direction_set(16)
        di = 0  # +X 方向
        dx, dy, _ = dirs[di]
        seg_len = 8.0
        hops = 3
        total = seg_len * hops
        cache = build_hr_cache(f, 16, seg_len)
        via_hops = hrc_ray(cache, f.w, 4.0, 16.0, di, dirs, total)
        brute_lum, brute_trans, _ = march(f, 4.0, 16.0, dx, dy, total)
        for c in range(3):
            self.assertAlmostEqual(via_hops[c], brute_lum[c], places=9)

    def test_cascade_probe_counts(self) -> None:
        f = make_scene(32, 32)
        cfg = CascadeConfig(s0=2, a0=8, cascades=3, ell_factor=2.0, min_dirs=2)
        cascades = build_cascades(f, cfg)
        self.assertEqual([(c.nx, c.ny) for c in cascades], [(16, 16), (8, 8), (4, 4)])
        self.assertEqual([c.n_dirs for c in cascades], [8, 4, 2])

    def test_rc_empty_field_is_black_and_sparse_bound(self) -> None:
        empty = Field(16, 16)
        cfg = CascadeConfig(s0=2, a0=8, cascades=2, ell_factor=2.0)
        cascades = build_cascades(empty, cfg)
        img, stats = rc_render(empty, cascades)
        self.assertTrue(all(px == (0.0, 0.0, 0.0) for row in img for px in row))
        self.assertGreater(stats["stored_intervals"], 0)

        # Sparse: eps 枝刈りの誤差は eps 以下（全局 j_max * 残り長バウンドによる）
        f = make_scene()
        dirs = direction_set(16)
        cache = build_hr_cache(f, 16, 8.0)
        smax = f.global_source_max()
        stats_hrc: dict = {}
        full = hrc_ray(cache, f.w, 4.0, 16.0, 0, dirs, 32.0, smax, 0.0, stats_hrc)
        eps = 0.5
        cut = hrc_ray(cache, f.w, 4.0, 16.0, 0, dirs, 32.0, smax, eps)
        for c in range(3):
            self.assertLessEqual(abs(full[c] - cut[c]), eps)

    def test_compare_identical_is_zero(self) -> None:
        grid = [[(1.0, 2.0, 3.0), (0.5, 0.5, 0.5)]]
        m = compare_grids(grid, grid)
        self.assertEqual(m["mae"], 0.0)
        self.assertEqual(m["rmse"], 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
