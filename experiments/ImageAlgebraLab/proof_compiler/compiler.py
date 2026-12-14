"""Cold, exact compiler for periodic premultiplied RGBA. Python 3.10+."""
from fractions import Fraction as Q
from functools import lru_cache
from math import prod


class Unsupported(ValueError):
    """Keep the original pipeline."""


def number(x):
    if type(x) not in (int, str, Q):
        raise Unsupported("use integers or rational strings")
    v = Q(x)
    if max(v.numerator.bit_length(), v.denominator.bit_length()) > 512:
        raise Unsupported("coefficient limit")
    return v


def put(p, m, v):
    v = number(p.get(m, 0) + v)
    if v:
        p[m] = v
    else:
        p.pop(m, None)
    if len(p) > 30000:
        raise Unsupported("term limit")


def difference(a, b):
    p = a.copy()
    for m, v in b.items():
        put(p, m, -v)
    return p


class Code:
    """One scalar instruction per register, shared across the four roots."""
    def __init__(self):
        self.ops = []
        self.ids = {}

    def emit(self, op, *args):
        if op in ("+", "*"):
            args = tuple(sorted(args))
        key = (op, *args)
        if key not in self.ids:
            if len(self.ops) >= 60000:
                raise Unsupported("instruction limit")
            self.ids[key] = len(self.ops)
            self.ops.append(key)
        return self.ids[key]

    def const(self, x):
        return self.emit("q", number(x))

    def scale(self, i, k):
        return i if k == 1 else self.emit("*", i, self.const(k))

    def total(self, ids):
        it = iter(ids)
        i = next(it, None)
        if i is None:
            return self.const(0)
        for j in it:
            i = self.emit("+", i, j)
        return i

    def finish(self, roots):
        return tuple(self.ops), tuple(roots)


def lower(graph, size, alpha):
    w, h = size
    if any(type(n) is not int or n <= 0 for n in size):
        raise Unsupported("extent")
    if not 1 <= len(graph) <= 64:
        raise Unsupported("graph limit")
    code = Code()
    visits = 0

    def ref(i, j, x, y, c):
        if type(j) is not int or not 0 <= j < i:
            raise Unsupported("not topological")
        return visit(j, x % w, y % h, c)

    @lru_cache(None)
    def visit(i, x, y, c):
        nonlocal visits
        visits += 1
        if visits > 100000:
            raise Unsupported("request limit")
        node = graph[i]
        def parent(j):
            return ref(i, j, x, y, c)
        match node:
            case ["Source", str(name)]:
                if c == 3 and name in alpha:
                    return code.const(alpha[name])
                return code.emit("read", (name, x, y, c))
            case ["TranslateX", j, dx] if type(dx) is int and abs(dx) <= 32:
                return ref(i, j, x + dx, y, c)
            case ["Mean5", j]:
                taps = (ref(i, j, x+u, y+v, c)
                        for v in range(-2, 3) for u in range(-2, 3))
                return code.scale(code.total(taps), Q(1, 25))
            case ["Warm" | "Cool" as kind, j]:
                gain = ("1", "11/20", "1/4", "1") if kind == "Warm" else (
                    "1/5", "13/20", "1", "1")
                return code.scale(parent(j), Q(gain[c]) * Q(5 if kind == "Warm" else 3, 8))
            case ["Over", j, k]:
                a = ref(i, j, x, y, 3)
                t = code.emit("+", code.const(1), code.scale(a, -1))
                return code.emit("+", parent(j), code.emit("*", t, parent(k)))
            case ["Scale", j, k]:
                return code.scale(parent(j), number(k))
            case ["Add", j, k]:
                return code.emit("+", parent(j), parent(k))
            case _:
                raise Unsupported(str(node))

    roots = [visit(len(graph)-1, 0, 0, c) for c in range(4)]
    return code.finish(roots)


def expand(program):
    """Replay actual instructions in the rational polynomial ring."""
    ops, roots = program
    values = []
    work = stored = 0
    for op, *args in ops:
        a = args[0]
        if op == "q":
            p = {(): a} if a else {}
        elif op == "read":
            p = {(a,): Q(1)}
        else:
            l, r = values[a], values[args[1]]
            work += len(l)*len(r) if op == "*" else len(l)+len(r)
            if work > 2000000:
                raise Unsupported("expansion limit")
            if op == "+":
                p = l.copy()
                for m, v in r.items():
                    put(p, m, v)
            elif op == "*":
                p = {}
                for m, v in l.items():
                    for n, u in r.items():
                        if len(m)+len(n) > 8:
                            raise Unsupported("degree limit")
                        put(p, tuple(sorted(m+n)), v*u)
            else:
                raise Unsupported(op)
        stored += len(p)
        if stored > 300000:
            raise Unsupported("storage limit")
        values.append(p)
    return tuple(values[i] for i in roots)


def weight(m, v, bound):
    return abs(v)*prod(1 if key[3] == 3 else bound for key in m)


def error(before, after, bound):
    return tuple(sum((weight(m, v, bound) for m, v in difference(a, b).items()), Q(0))
                 for a, b in zip(before, after, strict=True))


def compare(left, right, size, *, alpha=None, bound=1):
    """Return zero exactly for polynomial identity on the independent input box."""
    bound = number(bound)
    fixed = {k: number(v) for k, v in (alpha or {}).items()}
    if bound <= 0 or any(not 0 <= a <= 1 for a in fixed.values()):
        raise Unsupported("domain")
    return error(expand(lower(left, size, fixed)), expand(lower(right, size, fixed)), bound)


def rebuild(polys, bound, budget):
    code = Code()
    roots = []
    for c, p in enumerate(polys):
        groups = {}
        remaining = budget if c != 3 else Q(0)
        for m, v in sorted(p.items(), key=lambda pair: (weight(*pair, bound), pair[0])):
            cost = weight(m, v, bound)
            if remaining and cost <= remaining:
                remaining -= cost
                continue
            term = None
            for key in m:
                i = code.emit("read", key)
                term = i if term is None else code.emit("*", term, i)
            if term is None:
                term = code.const(1)
            groups.setdefault(v, []).append(term)
        roots.append(code.total(code.scale(code.total(ids), v) for v, ids in groups.items()))
    return code.finish(roots)


def compile_graph(graph, size, *, alpha=None, bound=1, budget=0):
    bound, budget = number(bound), number(budget)
    fixed = {name: number(v) for name, v in (alpha or {}).items()}
    if bound <= 0 or budget < 0 or any(not 0 <= a <= 1 for a in fixed.values()):
        raise Unsupported("domain")
    original = lower(graph, size, fixed)
    polys = expand(original)
    zero = (Q(0),)*4
    best, errors, kind = original, zero, "original"
    for limit in sorted({Q(0), budget}):
        try:
            candidate = rebuild(polys, bound, limit)
            if len(candidate[0]) >= len(best[0]):
                continue
            residual = error(polys, expand(candidate), bound)
        except Unsupported:
            continue
        if residual[3] or max(residual) > limit:
            continue
        best, errors = candidate, residual
        kind = "exact" if errors == zero else "bounded"
    return {"size": tuple(size), "alpha": fixed, "bound": bound, "budget": budget,
            "program": best, "original_count": len(original[0]), "kind": kind,
            "error": errors, "degree": tuple(max(map(len, p), default=0) for p in polys)}


def execute(plan, read, x=0, y=0):
    """Trusted plan. Caller guarantees bounds also for omitted inputs."""
    ops, roots = plan["program"]
    w, h = plan["size"]
    regs = []
    for op, *args in ops:
        a = args[0]
        if op == "q":
            v = a
        elif op == "read":
            name, dx, dy, c = a
            v = number(read(name, (x+dx) % w, (y+dy) % h, c))
            if not (0 <= v <= 1 if c == 3 else abs(v) <= plan["bound"]):
                raise Unsupported("input out of bounds")
        elif op == "+":
            v = regs[a] + regs[args[1]]
        elif op == "*":
            v = regs[a] * regs[args[1]]
        else:
            raise Unsupported(op)
        regs.append(v)
    return tuple(regs[i] for i in roots)
