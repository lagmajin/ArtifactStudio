"""Version 3 Detail bundle. No native compiler is started here."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from compiler import Unsupported
from detail_emit import REVISION, shaders
from direct import select


LOOKUP = """StructuredBuffer<float2> pairs : register(t1);
float directCurve(float x, uint baseIndex, int first, int last, int bits) {
    float z = clamp(x, 0.0f, asfloat(uint(last+127)<<23));
    int exponent = int((asuint(z)>>23)&255u)-127;
    int band = clamp(exponent-first+1, 0, last-first);
    int e = first+max(0, band-1);
    uint n = 1u<<bits;
    precise float scaled = z*asfloat(uint(bits-e+127)<<23);
    precise float cell = scaled-(band==0 ? 0.0f : float(n));
    uint j = min(uint(cell), n-1u);
    precise float t = cell-float(j);
    float2 ab = pairs[baseIndex+uint(band)*n+j];
    precise float rise = ab.y-ab.x;
    precise float term = rise*t;
    precise float y = ab.x+term;
    return saturate(y);
}
"""


def call(item, arg):
    return (f"directCurve({arg},{item['offset']}u,{item['first']},"
            f"{item['last']},{item['bits']})")


def bundle(**params):
    raw, report = select(**params)
    reference, trial = shaders(report["curves"], lookup=LOOKUP, call=call)
    files = {"reference.hlsl": reference, "detail.hlsl": trial, "pairs.bin": raw}
    report.update(version=3, request=params, template=REVISION, gpu_arithmetic_proven=False,
                  sha256={k: sha256(v).hexdigest() for k, v in files.items()})
    files["direct.json"] = (json.dumps(report, default=str, indent=2, sort_keys=True)+"\n").encode()
    return files


def verify(folder, **params):
    for name, expected in bundle(**params).items():
        if (Path(folder)/name).read_bytes() != expected:
            raise Unsupported("replay mismatch: "+name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--bound", default="1")
    parser.add_argument("--budget", default="1/20000")
    parser.add_argument("--amount-only", action="store_true")
    parser.add_argument("--max-reads", type=int, default=26)
    parser.add_argument("--max-bytes", type=int, default=524288)
    args = parser.parse_args()
    opts = dict(bound=args.bound, budget=args.budget, guide=not args.amount_only,
                max_reads=args.max_reads, max_bytes=args.max_bytes)
    files = bundle(**opts)
    args.folder.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        (args.folder/name).write_bytes(data)
    verify(args.folder, **opts)
