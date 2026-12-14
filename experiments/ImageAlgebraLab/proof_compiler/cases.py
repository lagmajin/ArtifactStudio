"""Manual verification suite. Run only when tests are authorized."""
import unittest
from compiler import Q, Unsupported, compare, compile_graph, execute, expand, lower

S = [["Source", "x"]]
PAIR = S + [["Mean5", 0], ["Warm", 1], ["Cool", 1],
            ["Source", "bg"], ["Over", 3, 4], ["Over", 2, 5]]


def forms(g, size=(5, 5), alpha=None):
    return expand(lower(g, size, alpha or {}))


class Cases(unittest.TestCase):
    def test_shared(self):
        graph = S + [["Mean5", 0], ["Scale", 1, -1], ["Add", 1, 2]]
        plan = compile_graph(graph, (5, 5))
        self.assertEqual(plan["kind"], "exact")
        self.assertEqual(execute(plan, None), (0,)*4)
        self.assertEqual(forms(graph), forms(graph[:-1]+[["Add", 2, 1]]))

    def test_wrap(self):
        self.assertEqual(compare(S + [["TranslateX", 0, -5]], S, (5, 5)), (0,)*4)
        self.assertEqual(forms(S + [["Mean5", 0]], (1, 1)), forms(S, (1, 1)))

    def test_pair(self):
        fixed = {"x": Q(1, 2)}
        plan = compile_graph(PAIR, (5, 5), alpha=fixed)
        self.assertEqual(plan["degree"], (1,)*4)
        variable = compile_graph(PAIR, (1, 1))
        self.assertEqual(variable["degree"], (3,)*4)
        def white(name, x, y, c):
            return Q(1, 2) if name == "x" else 0
        a, b = Q(5, 16), Q(3, 16)
        expected = (a+(1-a)*b/5, a*Q(11, 20)+(1-a)*b*Q(13, 20),
                    a/4+(1-a)*b, a+(1-a)*b)
        for candidate in (plan, variable):
            self.assertEqual(execute(candidate, white), expected)
        self.assertNotEqual(forms(PAIR, (1, 1)),
                            forms(PAIR[:5]+[["Over", 2, 4], ["Over", 3, 5]], (1, 1)))

    def test_budget(self):
        mean = S + [["Mean5", 0]]
        for budget in (0, "1/50", "1/25"):
            plan = compile_graph(mean, (5, 5), budget=budget)
            loss = Q(1, 25) if budget == "1/25" else 0
            self.assertEqual(plan["error"], (loss, loss, loss, 0))
            for pos in range(27):
                def read(name, x, y, c):
                    if c == 3:
                        return 1
                    if c != 0:
                        return 0
                    return (1 if x+5*y == pos else 0) if pos < 25 else (1 if pos == 25 else -1)
                ref = Q(1, 25) if pos < 25 else Q(1 if pos == 25 else -1)
                for x in range(5):
                    for y in range(5):
                        r, g, b, a = execute(plan, read, x, y)
                        self.assertLessEqual(abs(r-ref), loss)
                        self.assertEqual((g, b, a), (0, 0, 1))

    def test_reject(self):
        for node in (["Detail", 0], ["Mean5", 1], ["TranslateX", 0, 33]):
            with self.assertRaises(Unsupported):
                compile_graph(S+[node], (5, 5))
        with self.assertRaises(Unsupported):
            execute(compile_graph(S, (1, 1)), lambda *args: 2)


if __name__ == "__main__":
    unittest.main()
