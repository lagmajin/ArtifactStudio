"""Compare both readbacks with the analytical certificate and a dyadic CPU oracle."""
import json
import math
from pathlib import Path
import struct
from emit import BOUND, SIZE, digest, verify
from compiler import Q, Unsupported


def pixels(name):
    raw = Path(name+".bin").read_bytes()
    if len(raw) != math.prod(SIZE)*16:
        raise Unsupported("readback extent")
    data = list(struct.iter_unpack("<4f", raw))
    if any(not math.isfinite(v) for p in data for v in p):
        raise Unsupported("nonfinite output")
    return data


def summarize():
    proof = verify()
    if not proof["accepted"]:
        raise Unsupported("candidate not certified")
    data, src, dst = map(pixels, ("input", "source", "trial"))
    w, h = SIZE
    masks = {k: [] for k in ("full", "border", "translucent", "hdr", "line")}
    peak = [0.0]*4
    cpu_peak = [[0.0]*4 for _ in range(2)]
    # The fixture uses multiples of 1/512. All five weighted products and
    # partial sums fit exactly in binary64, including negative values.
    for i, p in enumerate(data):
        y, x = divmod(i, w)
        if max(map(abs, p[:3])) > BOUND or not 0 <= p[3] <= 1:
            raise Unsupported("domain")
        values = [data[y*w+(x+j)%w] for j in (-2, -1, 0, 1, 2)]
        errors = []
        for c in range(4):
            a, b, center, d, e = (v[c] for v in values)
            oracle = (a*2 + (b+d)*32768 + center*65533 + e)/131072
            for j, actual in enumerate((src[i][c], dst[i][c])):
                cpu_peak[j][c] = max(cpu_peak[j][c], abs(actual-oracle))
            diff = abs(src[i][c]-dst[i][c])
            peak[c] = max(peak[c], diff)
            errors.append(diff)
        regions = dict(full=True, border=min(x, y, w-1-x, h-1-y)<4,
                       translucent=0<p[3]<1, hdr=max(p[:3])>1, line=abs(x-w//2)<=2)
        for name, active in regions.items():
            if active:
                masks[name].append(errors)
    limits = proof["trial_error"]
    stats = {}
    for name, rows in masks.items():
        if not rows:
            raise Unsupported("empty ROI: "+name)
        stats[name] = [dict(count=len(col), maximum=max(col), mae=math.fsum(col)/len(col),
                            over=sum(Q(v)>limits[c] for v in col))
                       for c, col in enumerate(zip(*rows))]
    cpu_limits = [proof["rounding_before"],
                  [a+b for a, b in zip(proof["rounding_after"], proof["algebraic"])]]
    passed = (all(Q(v)<=limit for v, limit in zip(peak, limits)) and
              all(Q(v)<=limit for row, bounds in zip(cpu_peak, cpu_limits)
                  for v, limit in zip(row, bounds)))
    times = [[], []]
    for n, line in enumerate(Path("timestamps.txt").read_text().splitlines()):
        i, ticks, freq = map(int, line.split())
        if i != (n//2+n%2)%2 or min(ticks, freq) <= 0:
            raise Unsupported("timestamp sequence")
        times[i].append(1000*ticks/freq)
    if any(len(row) != 200 for row in times):
        raise Unsupported("sample count")
    durations = [dict(p50=sorted(row)[99], p95=sorted(row)[189]) for row in times]
    hashes = {name: digest(Path(name).read_bytes()) for name in (
        "certificate.json", "input.bin", "source.hlsl", "trial.hlsl", "source.dxbc",
        "trial.dxbc", "source.bin", "trial.bin", "timestamps.txt", "adapter.txt")}
    return dict(numerical_pass=passed, adapter=Path("adapter.txt").read_text(encoding="utf8"),
                limits=limits, cpu_limits=cpu_limits, cpu_peaks=cpu_peak, roi=stats,
                milliseconds=durations, trial_lower_p95=durations[1]["p95"]<durations[0]["p95"],
                hashes=hashes)


if __name__ == "__main__":
    summary = summarize()
    Path("report.json").write_text(json.dumps(summary, default=str, indent=2)+"\n",
                                   encoding="utf8")
    if not summary["numerical_pass"]:
        raise SystemExit("numerical bound exceeded")
