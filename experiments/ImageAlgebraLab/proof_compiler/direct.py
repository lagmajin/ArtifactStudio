"""Direct addressing for x/(x+k). One packed pair per interval, no search."""
import struct
from dataclasses import dataclass
from compiler import Q, Unsupported, number
from fp32 import HALF_MIN, UNIT, rn
from lookup import input_error
from nonlinear import KNEE


@dataclass(frozen=True)
class Grid:
    first: int    # initial band [0,2**first]
    last: int     # domain [0,2**last]
    bits: int     # cells per band = 2**bits

    def __post_init__(self):
        if (not all(type(n) is int for n in (self.first, self.last, self.bits))
                or not -9 <= self.first <= self.last <= 6
                or not max(0, self.last) <= self.bits <= 16):
            raise Unsupported("grid domain")

    @property
    def count(self):
        return (self.last-self.first+1) << self.bits

    def bands(self):
        for band in range(self.last-self.first+1):
            e = self.first+max(0, band-1)
            yield (Q(2)**e if band else Q(0)), Q(2)**(e-self.bits)

    def address(self, x):
        z = rn(number(x))
        if not 0 <= z <= Q(2)**self.last:
            raise Unsupported("outside grid")
        word, = struct.unpack("<I", struct.pack("<f", float(z)))
        exponent = (word >> 23)-127
        band = min(self.last-self.first, max(0, exponent-self.first+1))
        e = self.first+max(0, band-1)
        n = 1 << self.bits
        s = z * Q(2)**(self.bits-e)
        local = s - (n if band else 0)
        j = min(int(local), n-1)
        return band*n+j, local-j


def encode(grid, k):
    out = bytearray()
    prev = None
    for left, step in grid.bands():
        a = rn(left/(left+k))
        if prev is not None and prev != a:
            raise Unsupported("discontinuous grid")
        for i in range(1, (1 << grid.bits)+1):
            x = left+i*step
            b = rn(x/(x+k))
            out.extend(struct.pack("<ff", float(a), float(b)))
            a = b
        prev = a
    return bytes(out)


def simulate(grid, raw, x):
    i, t = grid.address(x)
    a, b = map(Q, struct.unpack_from("<ff", raw, 8*i))
    return min(Q(1), max(Q(0), rn(a+rn(rn(b-a)*t))))


def bounds(grid, k):
    # At fixed width both the secant bound and the ideal rise peak at the left.
    interpolation = rise = Q(0)
    for l, step in grid.bands():
        r = l+step
        interpolation = max(interpolation, k*step**2/(4*(k+l)**2*(k+r)))
        rise = max(rise, k*step/((k+l)*(k+r)))
    storage = Q(1, 2**25)
    d = rise+2*storage
    sub = UNIT*d+HALF_MIN
    mul = UNIT*(d+sub)+HALF_MIN
    add = UNIT*(1+sub+mul)+HALF_MIN
    arithmetic = sub+mul+add
    entry = input_error(k)
    return dict(interpolation=interpolation, storage=storage, arithmetic=arithmetic,
                input=entry, error=entry+interpolation+storage+arithmetic)


def choices(k, last, calls, gain, max_bytes):
    rows = []
    for first in sorted({last, 0 if k == 1 else -9}):
        for bits in range(max(0, last), 17):
            grid = Grid(first, last, bits)
            if grid.count*8 > max_bytes:
                break
            rows.append(dict(first=first, last=last, bits=bits, count=grid.count,
                             calls=calls, gain=gain, **bounds(grid, k)))
    return rows


def select(*, bound=1, budget="1/20000", guide=True, max_reads=26, max_bytes=524288):
    b, limit = number(bound), number(budget)
    if not 0 < b <= 64 or limit <= 0 or type(guide) is not bool:
        raise Unsupported("invalid domain")
    if any(type(n) is not int or n < 0 for n in (max_reads, max_bytes)):
        raise Unsupported("invalid resource limit")
    reads = 26 if guide else 1
    if reads > max_reads:
        raise Unsupported("read limit")
    last = next(i for i in range(7) if b <= 2**i)
    ca = Q(27, 10)*b
    cg = 13*ca + Q(27, 8)*(Q(11, 20)*b+Q(1, 25)) + Q(189, 1000)
    guides = choices(1, last, 25, cg, max_bytes) if guide else [None]
    amounts = choices(KNEE, 0, 1, ca, max_bytes)
    best = None
    for g in guides:
        for a in amounts:
            size = 8*((g["count"] if g else 0)+a["count"])
            error = (cg*g["error"] if g else 0)+ca*a["error"]
            if size > max_bytes or error > limit:
                continue
            bands = sum(row["first"] != row["last"] for row in (g, a) if row)
            score = (size, bands, error)
            if best is None or score < best[0]:
                best = score, (g, a)
    if best is None:
        raise Unsupported("no feasible direct table; keep the original expression")
    score, pair = best
    raw = bytearray()
    info = []
    for item, k in zip(pair, (1, KNEE)):
        if item is None:
            info.append(None)
            continue
        grid = Grid(item["first"], item["last"], item["bits"])
        info.append(dict(item, offset=len(raw)//8))
        raw.extend(encode(grid, k))
    return bytes(raw), dict(curves=info, references_per_pixel=reads, table_bytes=score[0],
                            error_lookup_only=score[2], domain=b, budget=limit,
                            candidates=len(guides)*len(amounts))
