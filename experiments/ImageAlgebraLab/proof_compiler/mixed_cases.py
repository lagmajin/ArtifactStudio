"""Manual verification cases for explicit rounding sites."""
import unittest
from compiler import Code, Q, Unsupported, lower
from mixed import MIN16, MIN32, decide, execute, half, schedule


def pixel(program, red=1, bound=1):
    return execute(program, (1, 1), lambda n, x, y, c: (red, 0, 0, 1)[c], bound=bound)


class MixedCases(unittest.TestCase):
    def test_fma_shared_product(self):
        code = Code()
        t = Q(1, 2**23)
        p = code.emit("*", code.const(1+t), code.const(1-t))
        r = code.emit("+", p, code.const(-1))
        src = code.finish([r, p, code.const(0), code.const(1)])
        trial = schedule(src, fuse={r: p})
        self.assertEqual(pixel(src), (0, 1, 0, 1))
        self.assertEqual(pixel(trial), (-t*t, 1, 0, 1))
        check = decide(src, trial, budget="1/1000")
        self.assertTrue(check["accepted"])
        self.assertGreaterEqual(check["trial_error"][0], t*t)
        self.assertEqual(check["trial_error"][1:], (0, 0, 0))
        for kw in (dict(stores=[p]), dict(flush32=[p])):
            with self.assertRaises(Unsupported):
                schedule(src, fuse={r: p}, **kw)

    def test_half(self):
        src = lower([["Source", "x"]], (1, 1), {})
        trial = schedule(src, stores=[src[1][0]])
        x = 1+Q(1, 2048)
        self.assertEqual(pixel(trial, x, 2)[0], 1)
        self.assertTrue(decide(src, trial, bound=2, budget="1/512")["accepted"])
        reject = decide(src, trial, bound=2, budget="1/4096")
        self.assertFalse(reject["accepted"])
        self.assertEqual(reject["program"], src)
        self.assertFalse(decide(src, trial, bound=65505, budget=100)["accepted"])
        changed = schedule(src, stores=[src[1][3]])
        self.assertEqual(decide(src, changed, budget=1)["reason"], "alpha changed")
        self.assertEqual(half(65504), 65504)
        self.assertEqual(half(MIN16/1024), MIN16/1024)
        self.assertEqual(half(-MIN16/1024, True), 0)
        self.assertEqual(half(MIN16, True), MIN16)
        with self.assertRaises(Unsupported):
            half(65505)

    def test_flush(self):
        src = lower([["Source", "x"], ["Scale", 0, "1/2"]], (1, 1), {})
        r = src[1][0]
        trial = schedule(src, flush32=[r])
        self.assertEqual(pixel(src, MIN32)[0], MIN32/2)
        self.assertEqual(pixel(trial, MIN32)[0], 0)
        self.assertEqual(pixel(trial, 2*MIN32)[0], MIN32)
        self.assertTrue(decide(src, trial, budget="1/1000")["accepted"])

    def test_combined(self):
        code = Code()
        p = code.emit("*", code.emit("read", ("x", 0, 0, 0)), code.const(Q(1, 2)))
        r = code.emit("+", p, code.const(0))
        src = code.finish([r, code.const(0), code.const(0), code.const(1)])
        trial = schedule(src, fuse={r: p}, flush32=[r], stores=[r], flush16=[r])
        check = decide(src, trial, budget="1/1000")
        self.assertTrue(check["accepted"])
        for x in (MIN32, MIN16, 2*MIN16, Q(1, 2), 1):
            diff = abs(pixel(src, x)[0]-pixel(trial, x)[0])
            self.assertLessEqual(diff, check["trial_error"][0])


if __name__ == "__main__":
    unittest.main()
