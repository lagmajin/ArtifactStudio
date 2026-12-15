"""Validate the complete paired benchmark before summarizing it."""
import csv
import math
import statistics
import sys

with open(sys.argv[1], newline="") as stream:
    data = list(csv.DictReader(stream))
keys = [(int(r["w"]), int(r["case"]), int(r["frame"])) for r in data]
expected = [(w, k, f) for w in (3840, 7680) for k in range(7)
            for f in range(int(k != 0), 25)]
if sorted(keys) != expected:
    raise ValueError("missing, unknown or duplicate sample")


def stats(group, name):
    values = sorted(float(row[name]) for row in group)
    if not all(math.isfinite(v) and v > 0 for v in values):
        raise ValueError("invalid time")
    return statistics.mean(values), statistics.median(values), values[22]


print("width case patches rows(mean/median/p95) auto(mean/median/p95) speedup maxWork maxExtra")
for w in (3840, 7680):
    for k in range(7):
        group = [r for (width, case, f), r in zip(keys, data)
                 if width == w and case == k and f]
        a, b = stats(group, "rows"), stats(group, "auto")
        patches = sum(int(r["rectangles"]) > 0 for r in group)
        if k == 5 and patches:
            raise ValueError("unexpected full-frame patch")
        print(w, k, patches, *(f"{v:.3f}" for v in (*a, *b, a[1]/b[1])),
              max(int(r["work"]) for r in group), max(int(r["extra"]) for r in group))
