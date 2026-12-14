"""区間代数の単体検証。実行: python test_interval_algebra.py"""
import math
import random
import unittest

from light_transport import (
    IDENTITY,
    Interval,
    combine,
    prefix_scan,
    segment_interval,
    sequential_reduce,
    tree_reduce,
    truncated_sequential,
    vdist_inf,
)


def rnd_interval(rng: random.Random) -> Interval:
    lum = (rng.uniform(0, 3), rng.uniform(0, 3), rng.uniform(0, 3))
    trans = (rng.uniform(0, 1), rng.uniform(0, 1), rng.uniform(0, 1))
    return Interval(lum, trans)


class TestIntervalAlgebra(unittest.TestCase):
    def setUp(self) -> None:
        self.rng = random.Random(20261214)

    def test_identity_left_right(self) -> None:
        a = rnd_interval(self.rng)
        self.assertLessEqual(vdist_inf(combine(IDENTITY, a).L, a.L), 1e-15)
        self.assertLessEqual(vdist_inf(combine(a, IDENTITY).L, a.L), 1e-15)
        self.assertLessEqual(vdist_inf(combine(a, IDENTITY).T, a.T), 1e-15)

    def test_associativity(self) -> None:
        for _ in range(200):
            a, b, c = (rnd_interval(self.rng) for _ in range(3))
            left = combine(combine(a, b), c)
            right = combine(a, combine(b, c))
            self.assertLessEqual(vdist_inf(left.L, right.L), 1e-12)
            self.assertLessEqual(vdist_inf(left.T, right.T), 1e-12)

    def test_noncommutative_example_exists(self) -> None:
        a = Interval((2.0, 0.0, 0.0), (0.1, 1.0, 1.0))
        b = Interval((0.0, 0.0, 0.0), (0.9, 1.0, 1.0))
        self.assertGreater(vdist_inf(combine(a, b).L, combine(b, a).L), 0.1)

    def test_beer_segment_split_equivalence(self) -> None:
        source = (1.5, 0.4, 2.0)
        sigma = (0.3, 1.2, 0.05)
        whole = segment_interval(source, sigma, 2.0)
        halves = combine(segment_interval(source, sigma, 1.0),
                         segment_interval(source, sigma, 1.0))
        self.assertLessEqual(vdist_inf(whole.L, halves.L), 1e-12)
        self.assertLessEqual(vdist_inf(whole.T, halves.T), 1e-12)
        # Beer-Lambert: T = exp(-sigma*d)
        for c in range(3):
            self.assertAlmostEqual(whole.T[c], math.exp(-sigma[c] * 2.0), places=15)

    def test_opaque_segment_absorbs_tail(self) -> None:
        opaque = Interval((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
        tail = Interval((5.0, 5.0, 5.0), (1.0, 1.0, 1.0))
        merged = combine(opaque, tail)
        self.assertLessEqual(vdist_inf(merged.L, (0.0, 0.0, 0.0)), 1e-15)

    def test_tree_reduce_matches_sequential(self) -> None:
        for n in (1, 2, 3, 7, 64, 257):
            segs = [rnd_interval(self.rng) for _ in range(n)]
            seq = sequential_reduce(segs)
            tree = tree_reduce(segs)
            self.assertLessEqual(vdist_inf(seq.L, tree.L), 1e-12, f"n={n}")
            self.assertLessEqual(vdist_inf(seq.T, tree.T), 1e-12, f"n={n}")

    def test_prefix_scan_matches_sequential_prefixes(self) -> None:
        segs = [rnd_interval(self.rng) for _ in range(50)]
        scan = prefix_scan(segs)
        for i in range(len(segs)):
            expect = sequential_reduce(segs[: i + 1])
            self.assertLessEqual(vdist_inf(scan[i].L, expect.L), 1e-12)
            self.assertLessEqual(vdist_inf(scan[i].T, expect.T), 1e-12)

    def test_truncation_error_within_bound(self) -> None:
        # 強い吸収の後に強い放射が続くレイ。source_bound=放射上限。
        segs = [segment_interval((3.0, 3.0, 3.0), (2.0, 2.0, 2.0), 0.5) for _ in range(12)]
        segs += [segment_interval((10.0, 10.0, 10.0), (0.0, 0.0, 0.0), 0.5) for _ in range(8)]
        full = sequential_reduce(segs)
        eps = 1e-3
        cut, used = truncated_sequential(segs, source_bound=10.0, abs_eps=eps)
        self.assertLess(used, len(segs))
        self.assertLessEqual(vdist_inf(full.L, cut.L), eps)

    def test_invalid_interval_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Interval((0.0, 0.0, 0.0), (1.5, 1.0, 1.0))
        with self.assertRaises(ValueError):
            segment_interval((0.0, 0.0, 0.0), (-1.0, 0.0, 0.0), 1.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
