"""Detail guide approximations. Real arithmetic certificates, not GPU bounds."""
from bisect import bisect_left
from dataclasses import dataclass
from math import isqrt
from compiler import Q, Unsupported, number

K = tuple(Q(x, 16) for x in (1, 4, 6, 4, 1))
D = tuple(Q(x, 8) for x in (-1, -2, 0, 2, 1))
LUMA = tuple(Q(x, 10000) for x in (2126, 7152, 722))
TINT = (Q(1, 100), Q(1, 40), Q(1, 25))
KNEE = Q(1, 400)


@dataclass(frozen=True)
class Table:
    ends: tuple
    values: tuple
    error: Q

    def __call__(self, x):
        if not 0 <= x <= self.ends[-1]:
            raise Unsupported("outside table interval")
        j = max(1, bisect_left(self.ends, x))
        l, r = self.ends[j-1:j+1]
        a, b = self.values[j-1:j+1]
        return a+(b-a)*(x-l)/(r-l)


def table(k, end, tolerance, cap):
    """Bisect until every segment meets its analytic secant bound."""
    k, end, tolerance = map(Q, (k, end, tolerance))
    if min(k, end, tolerance) <= 0 or type(cap) is not int or not 1 <= cap <= 65536:
        raise Unsupported("invalid table parameters")
    ends = [Q(0)]
    stack = [(Q(0), end)]
    worst = Q(0)
    while stack:
        l, r = stack.pop()
        err = k*(r-l)**2/(4*(k+l)**2*(k+r))
        if err <= tolerance:
            ends.append(r)
            worst = max(worst, err)
        else:
            if len(ends)+len(stack)+1 > cap:
                raise Unsupported("segment limit")
            mid = (l+r)/2
            stack.extend(((mid, r), (l, mid)))
    return Table(tuple(ends), tuple(x/(k+x) for x in ends), worst)


@dataclass(frozen=True)
class Plan:
    bound: Q
    guide: Table | None
    amount: Table | None
    error: Q


def compile_detail(*, bound=1, budget="1/20000", guide=True, amount=True, cap=16384):
    b, budget = number(bound), number(budget)
    if b <= 0 or budget <= 0 or not (guide or amount):
        raise Unsupported("need positive domain, budget and an approximation")
    # Split the output allowance equally between the enabled sites.
    share = budget / (int(bool(guide)) + int(bool(amount)))
    ca = Q(27, 10)*b
    cg = 13*ca + Q(27, 8)*(Q(11, 20)*b + Q(1, 25)) + Q(189, 1000)
    g = table(1, b, share/cg, cap) if guide else None
    a = table(KNEE, 1, share/ca, cap) if amount else None
    total = cg*(g.error if g else 0) + ca*(a.error if a else 0)
    if total > budget:
        raise Unsupported("error budget")
    return Plan(b, g, a, total)


def edge_interval(squared):
    # Bound min(1,3*sqrt(squared)) with directed integer rounding.
    x = min(Q(1), 9*squared)
    scale = 1 << 96
    n = isqrt((x.numerator*scale**2)//x.denominator)
    lo = Q(n, scale)
    return lo, lo if lo*lo == x else Q(n+1, scale)


def detail_interval(patch, plan=None):
    """Center pixel of a post-warp 5x5 patch, row-major. None uses exact curves."""
    if len(patch) != 25:
        raise Unsupported("expected 25 pixels")
    smooth = [Q(0)]*3
    mean = second = gx = gy = Q(0)
    for i, pixel in enumerate(patch):
        r, g, b, alpha = map(number, pixel)
        rgb = r, g, b
        if not 0 <= alpha <= 1 or (plan and max(map(abs, rgb)) > plan.bound):
            raise Unsupported("input domain")
        if i == 12:
            center, a = rgb, alpha
        y, x = divmod(i, 5)
        w = K[x]*K[y]
        lum = sum(t*c for t, c in zip(LUMA, rgb))
        if plan and plan.guide:
            v = plan.guide(abs(lum)) * (-1 if lum < 0 else 1)
        else:
            v = lum/(1+abs(lum))
        for j in range(3):
            smooth[j] += w*rgb[j]
        mean += w*v
        second += w*v*v
        gx += D[x]*K[y]*v
        gy += K[x]*D[y]*v
    var = max(Q(0), second-mean*mean)
    amount = plan.amount(var) if plan and plan.amount else var/(var+KNEE)
    t = a*(Q(27, 20)*amount-Q(3, 4))
    relief = (3*gx-4*gy)/5
    edges = edge_interval(gx*gx+gy*gy)
    result = []
    for c, m, tint in zip(center, smooth, TINT):
        f = c+t*(c-m)
        ends = [f*(1-Q(11, 50)*e)+a*(Q(9, 50)*relief+e*tint) for e in edges]
        result.append((min(ends), max(ends)))
    return (*result, (a, a))
