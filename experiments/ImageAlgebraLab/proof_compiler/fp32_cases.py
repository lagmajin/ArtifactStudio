"""Run only with test authorization."""
import unittest
from fp32 import MAX, HALF_MIN, UNIT, Q, Unsupported, compile_fp32, execute_fp32, rn

S = [["Source", "x"]]
MEAN = S + [["Mean5", 0]]


class Binary32Cases(unittest.TestCase):
    def test_exact_identity_can_change(self):
        # Add x/2 so the combined coefficient exceeds the pruning budget.
        graph = S + [["Scale", 0, UNIT], ["Add", 0, 1],
                     ["Scale", 0, -1], ["Add", 2, 3],
                     ["Scale", 0, "1/2"], ["Add", 4, 5]]
        original = compile_fp32(graph, (1, 1))
        trial = compile_fp32(graph, (1, 1), budget="1/1000")
        self.assertEqual(trial["algebraic"], (0,)*4)
        half = Q(1, 2)
        self.assertEqual(execute_fp32(original, lambda *args: 1), (half,)*4)
        self.assertEqual(execute_fp32(trial, lambda *args: 1), (half+UNIT,)*3+(half,))
        self.assertGreaterEqual(trial["error"][0], UNIT)

    def test_rounding(self):
        self.assertEqual(rn(1+UNIT), 1)
        self.assertEqual(rn(1+3*UNIT), 1+4*UNIT)
        self.assertEqual(rn(-HALF_MIN), 0)
        self.assertEqual(rn(3*HALF_MIN), 4*HALF_MIN)
        self.assertEqual(rn(MAX), MAX)
        with self.assertRaises(Unsupported):
            rn(MAX+1)
        with self.assertRaises(Unsupported):
            compile_fp32(MEAN, (5, 5), bound=MAX)
        with self.assertRaises(Unsupported):
            compile_fp32(S, (1, 1), alpha={"x": "1/3"})

    def test_prune(self):
        source = compile_fp32(MEAN, (5, 5), budget="1/25")
        plan = compile_fp32(MEAN, (5, 5), budget="1/24")
        self.assertEqual(source["kind"], "original")
        self.assertEqual(plan["kind"], "fp32-bounded")
        self.assertEqual(plan["algebraic"], (Q(1, 25),)*3+(0,))
        self.assertGreater(plan["error"][0], Q(1, 25))
        self.assertLessEqual(max(plan["error"]), Q(1, 24))
        self.assertEqual(plan["error"][3], 0)
        for pos in range(27):
            def read(name, i, j, c):
                if c == 3:
                    return 1
                if c:
                    return 0
                if pos >= 25:
                    return 1 if pos == 25 else -1
                return int(i+5*j == pos)
            for x in range(5):
                for y in range(5):
                    a = execute_fp32(source, read, x, y)
                    b = execute_fp32(plan, read, x, y)
                    for u, v, limit in zip(a, b, plan["error"], strict=True):
                        self.assertLessEqual(abs(u-v), limit)

    def test_cross_term(self):
        graph = S + [["Scale", 0, "1/3"], ["Over", 1, 1],
                     ["Scale", 2, -1], ["Add", 2, 3]]
        plan = compile_fp32(graph, (1, 1), budget="1/1000")
        self.assertEqual(plan["kind"], "fp32-bounded")
        self.assertEqual(plan["algebraic"], (0,)*4)
        self.assertGreater(plan["rounding_before"][0], 0)
        self.assertEqual(execute_fp32(plan, lambda *args: 1), (0,)*4)


if __name__ == "__main__":
    unittest.main()
