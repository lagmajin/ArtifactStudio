"""Manual tests for the lookup contract; no native compiler needed."""
import unittest
from compiler import Q, Unsupported
from detail_emit import pack_curve
from lookup import candidate, segment_error, select, simulate
from nonlinear import KNEE, table


class LookupCases(unittest.TestCase):
    def test_intervals(self):
        for k, end in ((Q(1), 1), (Q(1), 2), (KNEE, 1)):
            tolerance = Q(1, 1000)
            _, stats = candidate(k, end, tolerance, 1024, 1)
            _, curve, _ = pack_curve(table(k, end, tolerance, 1024))
            peak = 0
            for l, r in zip(curve.ends, curve.ends[1:]):
                for x in (l, (l+r)/2, (2*l+r)/3, r):
                    y, reads = simulate(curve, x)
                    self.assertLessEqual(abs(y-x/(k+x)), stats["error"])
                    peak = max(peak, reads)
            self.assertEqual(peak, stats["references"])

    def test_resource_limits(self):
        for guide in (False, True):
            args = dict(guide=guide, budget="1/100")
            score, raw, info = select(**args)
            reads, size, err = score
            self.assertEqual(size, len(raw))
            self.assertEqual(reads, sum(row["references"] for row in info if row))
            self.assertLessEqual(err, Q(1, 100))
            self.assertEqual(select(**args, max_reads=reads, max_bytes=size)[0], score)
            with self.assertRaises(Unsupported):
                select(**args, max_reads=reads-1)
            with self.assertRaises(Unsupported):
                select(**args, max_reads=reads, max_bytes=size-1)

    def test_rejections(self):
        with self.assertRaises(Unsupported):
            segment_error(Q(0), Q(3, 4), Q(0), Q(1, 2))
        with self.assertRaises(Unsupported):
            select(cap=1)
        with self.assertRaises(Unsupported):
            select(bound=64, guide=True)


if __name__ == "__main__":
    unittest.main()
