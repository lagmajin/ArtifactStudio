"""Explicit precision changes on trusted scalar IR. No implicit contraction."""
from compiler import Code, Q, Unsupported, error, expand, number
from fp32 import HALF_MIN, UNIT, finite, rn

MIN32 = Q(1, 2**126)
MIN16 = Q(1, 2**14)


def half(x, flush=False):
    x = Q(x)
    if abs(x) > 65504:
        raise Unsupported("half range")
    if not x:
        return x
    e = abs(x.numerator).bit_length() - x.denominator.bit_length()
    if abs(x) < Q(2)**e:
        e -= 1
    step = Q(2)**max(-24, e-10)
    y = round(x/step)*step
    return Q(0) if flush and abs(y) < MIN16 else y


def schedule(program, *, fuse=None, stores=(), flush32=(), flush16=()):
    """fuse maps add index to its multiply operand. Stores follow named registers."""
    ops, roots = program
    fuse = dict(fuse or {})
    stores, flush32, flush16 = map(set, (stores, flush32, flush16))
    requested = set(fuse) | set(fuse.values()) | stores | flush32 | flush16
    if any(type(i) is not int or not 0 <= i < len(ops) for i in requested):
        raise Unsupported("unknown register")
    if not flush16 <= stores or any(ops[i][0] not in ("+", "*") for i in flush32):
        raise Unsupported("invalid flush site")
    for i, j in fuse.items():
        if (ops[i][0] != "+" or j not in ops[i][1:] or ops[j][0] != "*"
                or j in stores or j in flush32):
            raise Unsupported("invalid contraction or intervening precision boundary")

    # Trace live edges after contraction. Other uses still need a rounded product.
    edges = {}
    live = set(roots)
    for i in reversed(range(len(ops))):
        if i not in live:
            continue
        op, *args = ops[i]
        if i in fuse:
            j = fuse[i]
            args.remove(j)
            op, args = "fma", [*ops[j][1:], args[0]]
        if op not in ("q", "read"):
            live.update(args)
        edges[i] = op, args
    code, ids = Code(), {}
    for i in sorted(live):
        op, args = edges[i]
        if op not in ("q", "read"):
            args = [ids[j] for j in args]
        reg = code.emit(op, *args)
        if i in flush32:
            reg = code.emit("ftz", reg)
        if i in stores:
            reg = code.emit("half_ftz" if i in flush16 else "half", reg)
        ids[i] = reg
    return code.finish([ids[i] for i in roots])


def replay(program, code, ideal):
    """Intern structural identities or erase rounding for polynomial analysis."""
    ops, roots = program
    ids = []
    for op, *args in ops:
        if op not in ("q", "read"):
            args = [ids[i] for i in args]
        if ideal and op in ("half", "half_ftz", "ftz"):
            reg = args[0]
        elif ideal and op == "fma":
            reg = code.emit("+", code.emit("*", *args[:2]), args[2])
        else:
            reg = code.emit(op, *args)
        ids.append(reg)
    return code.finish([ids[i] for i in roots])


def analyze(program, bound):
    stats = []
    for op, *args in program[0]:
        if op == "read":
            m, d = finite(Q(1) if args[0][3] == 3 else bound), Q(0)
        elif op == "q":
            v = args[0]
            m, d = abs(v), abs(rn(v)-v)
        elif op in ("ftz", "half", "half_ftz"):
            m, d = stats[args[0]]
            u = m+d
            if op == "ftz":
                d += min(u, MIN32)
            elif u > 65504:
                raise Unsupported("possible half overflow")
            elif u:
                d += u/2048 + Q(1, 2**25)
                if op == "half_ftz":
                    d += MIN16
        elif op in ("+", "*", "fma"):
            a, da = stats[args[0]]
            b, db = stats[args[1]]
            if op == "+":
                m, d = a+b, da+db
            else:
                m, d = a*b, a*db+b*da+da*db
                if op == "fma":
                    c, dc = stats[args[2]]
                    m, d = m+c, d+dc
            u = finite(m+d)
            if u:
                d += UNIT*u + HALF_MIN
        else:
            raise Unsupported(op)
        if any(max(v.numerator.bit_length(), v.denominator.bit_length()) > 4096
               for v in (m, d)):
            raise Unsupported("precision limit")
        stats.append((m, d))
    return tuple(stats[i][1] for i in program[1])


def decide(source, trial, *, bound=1, budget=0):
    """Compare two scheduled programs on the same source domain and extent."""
    bound, budget = number(bound), number(budget)
    if bound <= 0 or budget < 0:
        raise Unsupported("domain")
    before = analyze(source, bound)
    result = dict(program=source, bound=bound, budget=budget, accepted=False,
                  rounding_before=before, reason="unsupported candidate")
    try:
        shared = Code()
        a = replay(source, shared, False)[1]
        b = replay(trial, shared, False)[1]
        if a[3] != b[3]:
            return dict(result, reason="alpha changed")
        after = analyze(trial, bound)
        delta = error(expand(replay(source, Code(), True)),
                      expand(replay(trial, Code(), True)), bound)
        total = tuple(Q(0) if i == j else before[c]+delta[c]+after[c]
                      for c, (i, j) in enumerate(zip(a, b, strict=True)))
    except Unsupported as exc:
        return dict(result, reason=str(exc))
    ok = max(total) <= budget
    return dict(result, accepted=ok, program=trial if ok else source,
                reason="within budget" if ok else "budget exceeded",
                trial_error=total, algebraic=delta, rounding_after=after)


def execute(program, size, read, *, bound=1, x=0, y=0):
    """Reference evaluation on exact, representable input values."""
    w, h = size
    bound = number(bound)
    regs = []
    for op, *args in program[0]:
        a = args[0]
        if op == "read":
            name, dx, dy, c = a
            v = number(read(name, (x+dx) % w, (y+dy) % h, c))
            if rn(v) != v or not (0 <= v <= 1 if c == 3 else abs(v) <= bound):
                raise Unsupported("input outside binary32 domain")
        elif op == "q":
            v = rn(a)
        elif op == "+":
            v = rn(regs[a]+regs[args[1]])
        elif op == "*":
            v = rn(regs[a]*regs[args[1]])
        elif op == "fma":
            v = rn(regs[a]*regs[args[1]]+regs[args[2]])
        elif op == "ftz":
            v = Q(0) if abs(regs[a]) < MIN32 else regs[a]
        elif op in ("half", "half_ftz"):
            v = half(regs[a], op == "half_ftz")
        else:
            raise Unsupported(op)
        regs.append(v)
    return tuple(regs[i] for i in program[1])
