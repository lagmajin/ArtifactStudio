"""Manual cases for the real-arithmetic Detail certificate."""
import unittest
from nonlinear import Q, Unsupported, compile_detail, detail_interval, table, KNEE


def gray(x, a=1):
    return (x, x, x, a)


class NonlinearCases(unittest.TestCase):
    def test_secants(self):
        for k in (Q(1), KNEE):
            lut = table(k, 1, Q(1, 1000), 512)
            for x in lut.ends:
                self.assertEqual(lut(x), x/(k+x))
            for l, r in zip(lut.ends, lut.ends[1:]):
                x = (l+r)/2
                self.assertTrue(0 <= x/(k+x)-lut(x) <= lut.error)

    def test_limits(self):
        with self.assertRaises(Unsupported):
            compile_detail(cap=1)
        with self.assertRaises(Unsupported):
            detail_interval([gray(2)]*25, compile_detail(budget="1/10"))

    def test_center(self):
        for guide, amount in ((True, False), (False, True), (True, True)):
            plan = compile_detail(bound=64, guide=guide, amount=amount, cap=65536)
            self.assertLessEqual(plan.error, Q(1, 20000))
            for a in (Q(0), Q(1, 2), Q(1)):
                for value in (Q(1, 7), Q(64), Q(-1, 3)):
                    flat = [gray(a*value, a)]*25
                    self.assertEqual(detail_interval(flat, plan),
                                     ((a*value, a*value),)*3+((a, a),))
                for value in (Q(1, 19), Q(1), Q(64)):
                    for pattern in ([int(i == 12) for i in range(25)],
                                    [1 if i % 5 < 2 else -1 for i in range(25)],
                                    [(-1)**i for i in range(25)]):
                        patch = [gray(a*value*s, a) for s in pattern]
                        original = detail_interval(patch)
                        trial = detail_interval(patch, plan)
                        self.assertEqual(original[3], trial[3])
                        for (lo, hi), (l, h) in zip(original[:3], trial[:3]):
                            self.assertLessEqual(max(abs(hi-l), abs(h-lo)), plan.error)


if __name__ == "__main__":
    unittest.main()
