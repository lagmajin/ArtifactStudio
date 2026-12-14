"""Binary32 error analysis for the lab's scalar IR, with gradual underflow."""
from compiler import Code, Q, Unsupported, error, expand, lower, number, rebuild

MAX = Q((2**24 - 1) * 2**104)
UNIT = Q(1, 2**24)
HALF_MIN = Q(1, 2**150)
ZERO = (Q(0),) * 4


def finite(x):
    if abs(x) > MAX:
        raise Unsupported("binary32 range cannot be guaranteed")
    return x


def rn(x):
    """Direct rational to binary32 value. Zero signs are identified."""
    x = finite(Q(x))
    if not x:
        return x
    e = abs(x.numerator).bit_length() - x.denominator.bit_length()
    if abs(x) < Q(2)**e:
        e -= 1
    step = Q(2)**max(-149, e-23)
    return round(x / step) * step


def propagate(program, bound):
    ops, roots = program
    stats = []
    for op, *args in ops:
        if op == "read":
            m, e = finite(Q(1) if args[0][3] == 3 else bound), Q(0)
        elif op == "q":
            v = args[0]
            m, e = abs(v), abs(rn(v)-v)
        else:
            a, da = stats[args[0]]
            b, db = stats[args[1]]
            if op == "+":
                m, inherited = a+b, da+db
            elif op == "*":
                m, inherited = a*b, a*db+b*da+da*db
            else:
                raise Unsupported(op)
            upper = finite(m+inherited)
            e = inherited + (UNIT*upper + HALF_MIN if upper else 0)
        if any(max(v.numerator.bit_length(), v.denominator.bit_length()) > 4096
               for v in (m, e)):
            raise Unsupported("analysis precision limit")
        stats.append((m, e))
    return tuple(stats[i][1] for i in roots)


def preserve_alpha(original, candidate):
    """Keep exactly the original alpha expression, with shared scalar registers."""
    code = Code()
    roots = []
    for (ops, outputs), channels in ((candidate, (0, 1, 2)), (original, (3,))):
        needed = {outputs[c] for c in channels}
        for i in reversed(range(len(ops))):
            if i in needed and ops[i][0] in ("+", "*"):
                needed.update(ops[i][1:])
        ids = {}
        for i in sorted(needed):
            op, *args = ops[i]
            if op in ("+", "*"):
                args = [ids[j] for j in args]
            ids[i] = code.emit(op, *args)
        roots.extend(ids[outputs[c]] for c in channels)
    return code.finish(roots)


def compile_fp32(graph, size, *, budget=0, bound=1, alpha=None):
    """Budget is the allowed output deviation from the original binary32 IR."""
    bound, budget = number(bound), number(budget)
    fixed = {k: number(v) for k, v in (alpha or {}).items()}
    if bound <= 0 or budget < 0 or any(not 0 <= v <= 1 or rn(v) != v
                                      for v in fixed.values()):
        raise Unsupported("binary32 domain")
    source = lower(graph, size, fixed)
    polys = expand(source)
    baseline = propagate(source, bound)
    best = dict(size=tuple(size), bound=bound, alpha=fixed, budget=budget,
                program=source, original_count=len(source[0]), kind="original",
                rounding_before=baseline, rounding_after=baseline,
                algebraic=ZERO, error=ZERO)
    for limit in sorted({Q(0), budget}):
        try:
            trial = preserve_alpha(source, rebuild(polys, bound, limit))
            if len(trial[0]) >= len(best["program"][0]):
                continue
            delta = error(polys, expand(trial), bound)
            after = propagate(trial, bound)
        except Unsupported:
            continue
        total = tuple(delta[c]+baseline[c]+after[c] for c in range(3)) + (Q(0),)
        if not delta[3] and max(total) <= budget:
            best.update(program=trial, kind="fp32-bounded", rounding_after=after,
                        algebraic=delta, error=total)
    return best


def execute_fp32(plan, read, x=0, y=0):
    """Numerical reference only. Omitted inputs must also satisfy the contract."""
    ops, roots = plan["program"]
    w, h = plan["size"]
    regs = []
    for op, *args in ops:
        if op == "read":
            name, dx, dy, c = args[0]
            v = number(read(name, (x+dx) % w, (y+dy) % h, c))
            if rn(v) != v or not (0 <= v <= 1 if c == 3 else abs(v) <= plan["bound"]):
                raise Unsupported("input is not an in-domain binary32 value")
        elif op == "q":
            v = rn(args[0])
        elif op == "+":
            v = rn(regs[args[0]] + regs[args[1]])
        elif op == "*":
            v = rn(regs[args[0]] * regs[args[1]])
        else:
            raise Unsupported(op)
        regs.append(v)
    return tuple(regs[i] for i in roots)
