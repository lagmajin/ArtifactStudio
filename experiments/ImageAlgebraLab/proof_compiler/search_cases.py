"""Manual checks, separate from the native measurement."""
import unittest
from compiler import Q, Unsupported
from emit import BOUND, BUDGET, SIZE, graph, shader
from search import detail_search, search


class SearchCases(unittest.TestCase):
    def test_minimum(self):
        src, proof, log = search(graph(), SIZE, BOUND, BUDGET)
        self.assertEqual(len(log["candidates"]), 64)
        self.assertEqual(log["best"], min(s for s, ok in log["candidates"] if ok))
        self.assertEqual(proof["algebraic"], (Q(1, 65536),)*3+(0,))
        self.assertLessEqual(max(proof["trial_error"]), BUDGET)
        self.assertNotEqual(shader(src, SIZE), shader(proof["program"], SIZE))

    def test_identity(self):
        src, proof, _ = search(graph(), SIZE, BOUND, 0)
        self.assertEqual(src, proof["program"])

    def test_capacity(self):
        with self.assertRaises(Unsupported):
            search(graph(), SIZE, BOUND, 2)

    def test_split(self):
        best, options = detail_search(budget="1/10", parts=4)
        self.assertEqual(len(options), 3)
        self.assertEqual(best, min(options))
        self.assertLessEqual(best[1], Q(1, 10))


if __name__ == "__main__":
    unittest.main()
