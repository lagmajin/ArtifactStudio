"""Manual checks for direct addressing, conditional error and bundle integrity."""
import struct
import tempfile
import unittest
from pathlib import Path

from compiler import Q, Unsupported
from direct import Grid, bounds, encode, select, simulate
from direct_emit import bundle, verify
from fp32 import rn
from nonlinear import KNEE


class DirectCases(unittest.TestCase):
    def test_all_cells(self):
        for grid, k in ((Grid(0, 0, 5), 1), (Grid(-9, 0, 5), KNEE), (Grid(0, 6, 6), 1)):
            raw = encode(grid, k)
            self.assertEqual(len(raw), grid.count*8)
            limit = bounds(grid, k)["error"]
            prev = None
            for band, (left, step) in enumerate(grid.bands()):
                for j in range(1 << grid.bits):
                    i = (band << grid.bits)+j
                    a, b = struct.unpack_from("<ff", raw, 8*i)
                    self.assertLessEqual(a, b)
                    if prev is not None:
                        self.assertEqual(a, prev)
                    prev = b
                    l = left+j*step
                    self.assertEqual(grid.address(l), (i, 0))
                    self.assertEqual(grid.address(l+step/2), (i, Q(1, 2)))
                    for x in (l, l+step/3, l+step/2, l+step):
                        self.assertLessEqual(abs(simulate(grid, raw, x)-x/(k+x)), limit)
            self.assertEqual(grid.address(Q(2)**grid.last), (grid.count-1, 1))
            self.assertEqual(grid.address(Q(1, 2**149))[0], 0)

    def test_band_edges(self):
        grid = Grid(-9, 0, 5)
        for e in range(-9, 0):
            x = Q(2)**e
            n = (e+10)*32
            for z, i in ((x-Q(2)**(e-24), n-1), (x, n), (x+Q(2)**(e-23), n)):
                self.assertEqual(rn(z), z)
                self.assertEqual(grid.address(z)[0], i)

    def test_limits(self):
        for guide in (False, True):
            args = dict(guide=guide, bound=1)
            raw, report = select(**args)
            self.assertEqual(len(raw), report["table_bytes"])
            self.assertLessEqual(report["error_lookup_only"], Q(1, 20000))
            self.assertEqual(report["references_per_pixel"], 26 if guide else 1)
            with self.assertRaises(Unsupported):
                select(**args, max_reads=report["references_per_pixel"]-1)
            with self.assertRaises(Unsupported):
                select(**args, max_bytes=len(raw)-1)
        with self.assertRaises(Unsupported):
            select(bound=64, guide=True)
        _, report = select(bound=64, guide=False)
        self.assertIsNone(report["curves"][0])

    def test_emission(self):
        args = dict(budget="1/100", bound=2)
        files = bundle(**args)
        self.assertNotIn(b"while", files["detail.hlsl"])
        self.assertNotIn(b"lookupCurve", files["detail.hlsl"])
        self.assertEqual(files["detail.hlsl"].count(b"directCurve("), 3)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            for name, data in files.items():
                (dest/name).write_bytes(data)
            verify(dest, **args)
            (dest/"pairs.bin").write_bytes(b"damaged")
            with self.assertRaises(Unsupported):
                verify(dest, **args)


if __name__ == "__main__":
    unittest.main()
