"""Manual cases. Does not invoke a GPU compiler."""
import tempfile
import unittest
from pathlib import Path

from detail_emit import bundle, curves, pack_curve, verify
from nonlinear import KNEE, Q, Table, Unsupported, detail_interval


class DetailEmission(unittest.TestCase):
    def test_intervals(self):
        for b in (1, 2, 64):
            plan, raw, info = curves(b, "1/20000", 65536)
            self.assertEqual(plan.guide is None, b == 64)
            self.assertLessEqual(plan.error, Q(1, 20000))
            self.assertEqual(len(raw), 8*sum(i["count"] for i in info if i))
            for lut, k in ((plan.guide, 1), (plan.amount, KNEE)):
                if lut is None:
                    continue
                for l, r in zip(lut.ends, lut.ends[1:]):
                    self.assertLess(l, r)
                    for x in (l, (l+r)/2, r):
                        self.assertLessEqual(abs(lut(x)-x/(k+x)), lut.error)
            for sign in (-1, 1):
                patch = [(0, 0, 0, 1)]*25
                patch[11] = (sign*b, sign*b, sign*b, 1)
                reference = detail_interval(patch)
                candidate = detail_interval(patch, plan)
                self.assertEqual(reference[3], candidate[3])
                for (l, r), (u, v) in zip(reference[:3], candidate[:3]):
                    self.assertLessEqual(max(abs(l-v), abs(r-u)), plan.error)

    def test_rejection(self):
        with self.assertRaises(Unsupported):
            pack_curve(Table((Q(0), Q(1, 3)), (Q(0), Q(1, 4)), Q(0)))
        with self.assertRaises(Unsupported):
            curves(64, "1/10000000", 65536)

    def test_replay(self):
        params = dict(bound=1, budget="1/100")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, data in bundle(**params).items():
                (folder/name).write_bytes(data)
            verify(folder, **params)
            file = folder/"knots.bin"
            data = bytearray(file.read_bytes())
            data[-1] ^= 1
            file.write_bytes(data)
            with self.assertRaises(Unsupported):
                verify(folder, **params)


if __name__ == "__main__":
    unittest.main()
