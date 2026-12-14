"""Conditional binary32 lookup bounds. The rest of Detail is evaluated over reals."""
import json
from hashlib import sha256
from pathlib import Path

from compiler import Q, Unsupported, number
from detail_emit import REVISION, pack_curve, shaders
from fp32 import HALF_MIN, UNIT, rn
from nonlinear import KNEE, table


def input_error(k):
    return UNIT/(4*(1-UNIT)) + HALF_MIN/k


def segment_error(l, r, a, b):
    width = r-l
    if not (0 <= l < r and 0 <= a <= b <= 1):
        raise Unsupported("invalid segment")
    if any(rn(v) != v for v in (l, r, width, a, b)):
        raise Unsupported("inexact segment width")
    if any(n & (n-1) for n in (width.numerator, width.denominator)):
        raise Unsupported("only dyadic power-of-two widths")
    numerator = UNIT*width + HALF_MIN
    ratio = numerator/width
    t_error = ratio + UNIT*(1+ratio) + HALF_MIN
    delta = b-a
    slope = rn(delta)
    # Saturated t lies in [0,1]. d is the rounded rise, not a derivative.
    product_error = abs(slope-delta) + delta*t_error + UNIT*slope + HALF_MIN
    return product_error + UNIT*(b+product_error) + HALF_MIN


def simulate(curve, x):
    """Return the scalar output and number of logical knot references."""
    x = number(x)
    if not 0 <= x <= curve.ends[-1]:
        raise Unsupported("lookup domain")
    z = rn(x)
    lo, hi, reads = 0, len(curve.ends)-1, 2
    while hi-lo > 1:
        mid = (lo+hi)//2
        reads += 1
        if curve.ends[mid] < z:
            lo = mid
        else:
            hi = mid
    l, r = curve.ends[lo], curve.ends[hi]
    a, b = curve.values[lo], curve.values[hi]
    t = min(Q(1), max(Q(0), rn(rn(z-l)/rn(r-l))))
    y = rn(a + rn(rn(b-a)*t))
    return min(Q(1), max(Q(0), y)), reads


def candidate(k, end, tolerance, cap, calls):
    exact = table(k, end, tolerance, cap)
    data, lut, storage = pack_curve(exact)
    arithmetic = max(segment_error(l, r, a, b)
                     for l, r, a, b in zip(lut.ends, lut.ends[1:],
                                           lut.values, lut.values[1:]))
    count = len(lut.ends)
    metrics = dict(count=count, calls=calls, references=calls*((count-2).bit_length()+2),
                   interpolation=exact.error, storage=storage, arithmetic=arithmetic,
                   input=input_error(k), error=lut.error+arithmetic+input_error(k))
    return data, metrics


def select(*, bound=1, budget="1/20000", guide=True, cap=65536,
           max_reads=None, max_bytes=None):
    b, limit = number(bound), number(budget)
    if b <= 0 or rn(b) != b or limit <= 0 or type(guide) is not bool:
        raise Unsupported("lookup domain")
    if any(x is not None and (type(x) is not int or x < 0) for x in (max_reads, max_bytes)):
        raise Unsupported("resource budget")
    ca = Q(27, 10)*b
    cg = 13*ca + Q(27, 8)*(Q(11, 20)*b+Q(1, 25)) + Q(189, 1000)
    options = []
    for k, end, gain, calls in ((1, b, cg, 25), (KNEE, Q(1), ca, 1)):
        if k == 1 and not guide:
            options.append([(b"", None)])
            continue
        choices = []
        for factor in (Q(1), Q(1, 2), Q(1, 4), Q(1, 8)):
            try:
                raw, stats = candidate(k, end, limit*factor/gain, cap, calls)
            except Unsupported:
                continue
            choices.append((raw, dict(stats, factor=factor, gain=gain)))
        options.append(choices)
    best = None
    for gdata, g in options[0]:
        for adata, a in options[1]:
            err = (cg*g["error"] if g else 0) + ca*a["error"]
            reads = (g["references"] if g else 0) + a["references"]
            size = len(gdata)+len(adata)
            if err > limit or (max_reads is not None and reads > max_reads):
                continue
            if max_bytes is not None and size > max_bytes:
                continue
            score = (reads, size, err)
            if best is None or score < best[0]:
                info = [dict(g, offset=0) if g else None, dict(a, offset=len(gdata)//8)]
                best = score, gdata+adata, info
    if best is None:
        raise Unsupported("no certified lookup configuration within the supplied limits")
    return best


def bundle(**params):
    (reads, size, err), data, info = select(**params)
    reference, trial = shaders(info)
    files = {"reference.hlsl": reference, "detail.hlsl": trial, "knots.bin": data}
    cert = dict(version=2, template=REVISION, domain=number(params.get("bound", 1)),
                budget=number(params.get("budget", "1/20000")), request=params,
                references_per_pixel=reads, table_bytes=size, error_lookup_only=err,
                curves=info, gpu_arithmetic_proven=False,
                sha256={k: sha256(v).hexdigest() for k, v in files.items()})
    files["lookup.json"] = (json.dumps(cert, default=str, indent=2, sort_keys=True)+"\n").encode()
    return files


def verify(folder, **params):
    for name, data in bundle(**params).items():
        if (Path(folder)/name).read_bytes() != data:
            raise Unsupported("replay mismatch: "+name)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--bound", default="1")
    parser.add_argument("--budget", default="1/20000")
    parser.add_argument("--amount-only", action="store_true")
    parser.add_argument("--max-reads", type=int)
    parser.add_argument("--max-bytes", type=int)
    args = parser.parse_args()
    opts = dict(bound=args.bound, budget=args.budget, guide=not args.amount_only,
                max_reads=args.max_reads, max_bytes=args.max_bytes)
    files = bundle(**opts)
    args.folder.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        (args.folder/name).write_bytes(data)
    verify(args.folder, **opts)
