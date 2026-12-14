"""Finite searches. Only certify minima inside the explicitly enumerated family."""
from itertools import product
from compiler import Q, Unsupported, expand, lower, number, rebuild, weight
from fp32 import preserve_alpha
from mixed import decide, schedule
from nonlinear import KNEE, table


def detail_search(bound=1, budget="1/20000", cap=16384, parts=8):
    """Minimum segment count among the nonempty two-table budget splits."""
    b, limit = number(bound), number(budget)
    if b <= 0 or limit <= 0 or type(parts) is not int or not 2 <= parts <= 64:
        raise Unsupported("search domain")
    ca = Q(27, 10)*b
    cg = 13*ca + Q(27, 8)*(Q(11, 20)*b + Q(1, 25)) + Q(189, 1000)
    options = []
    for i in range(1, parts):
        try:
            g = table(1, b, limit*i/(parts*cg), cap)
            a = table(KNEE, 1, limit*(parts-i)/(parts*ca), cap)
        except Unsupported:
            continue
        error = g.error*cg + a.error*ca
        if error <= limit:
            options.append((len(g.ends)+len(a.ends)-2, error, i))
    if not options:
        raise Unsupported("no feasible split")
    return min(options), options


def flush(program):
    return schedule(program, flush32=[i for i, op in enumerate(program[0])
                                      if op[0] in ("+", "*")])


def cost(program):
    ops = program[0]
    return (sum(op[0] in ("+", "*") for op in ops),
            sum(op[0] == "read" for op in ops), len(ops))


def search(graph, size, bound, budget):
    """Enumerate all affordable monomial subsets, with one canonical lowering each."""
    bound, budget = number(bound), number(budget)
    if bound <= 0 or budget < 0:
        raise Unsupported("invalid domain")
    original = lower(graph, size, {})
    source = flush(original)
    polys = expand(original)
    optional = [(c, m) for c in range(3) for m, v in sorted(polys[c].items())
                if weight(m, v, bound) <= budget]
    if len(optional) > 12:
        raise Unsupported("subset limit")
    baseline = decide(source, source, bound=bound, budget=budget)
    if not baseline["accepted"]:
        raise Unsupported("baseline analysis failed")
    rows = []
    best = (cost(source), Q(0), -1)
    selected = baseline
    for mask, flags in enumerate(product((False, True), repeat=len(optional))):
        candidate = [p.copy() for p in polys]
        for drop, (c, m) in zip(flags, optional):
            if drop:
                del candidate[c][m]
        # A capacity failure cannot silently shrink the search family.
        trial = flush(preserve_alpha(original, rebuild(candidate, bound, Q(0))))
        proof = decide(source, trial, bound=bound, budget=budget)
        if "trial_error" not in proof:
            raise Unsupported(proof["reason"])
        score = (cost(trial), max(proof["trial_error"]), mask)
        rows.append((score, proof["accepted"]))
        if proof["accepted"] and score < best:
            best, selected = score, proof
    return source, selected, dict(original=cost(source), best=best,
                                  optional=optional, candidates=rows)
