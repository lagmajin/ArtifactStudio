"""Offline paired shaders for the post-warp Detail transform, not the linear probe."""
import json
import struct
from hashlib import sha256
from pathlib import Path

from compiler import Q, Unsupported, number
from fp32 import rn
from nonlinear import KNEE, Plan, Table, table

TEMPLATE = Path(__file__).resolve().parents[1] / "phase14" / "Detail.hlsl"
REVISION = "4e04de404c76c05c7d291b888e85f3833975185febf33ef2a34a6a7206f623c0"


def pack_curve(curve):
    """Require exact abscissae. Measure ordinate error after actual byte encoding."""
    raw = bytearray()
    values = []
    worst = Q(0)
    for x, y in zip(curve.ends, curve.values, strict=True):
        if rn(x) != x:
            raise Unsupported("inexact breakpoint")
        record = struct.pack("<ff", float(x), float(rn(y)))
        u, v = map(Q, struct.unpack("<ff", record))
        if u != x or not 0 <= v <= 1 or (values and v < values[-1]):
            raise Unsupported("invalid table encoding")
        worst = max(worst, abs(v-y))
        values.append(v)
        raw.extend(record)
    return bytes(raw), Table(curve.ends, tuple(values), curve.error+worst), worst


def curves(bound, budget, cap):
    b, budget = number(bound), number(budget)
    ca = Q(27, 10)*b
    cg = 13*ca + Q(27, 8)*(Q(11, 20)*b + Q(1, 25)) + Q(189, 1000)
    # Every ordinate is in [0,1]. Largest half spacing is 2^-25.
    reserve = Q(1, 2**25)
    both = budget > (cg+ca)*reserve
    remaining = budget - (cg+ca if both else ca)*reserve
    if b <= 0 or remaining <= 0 or rn(b) != b:
        raise Unsupported("domain or storage allowance")
    data, tables, info = bytearray(), [], []
    for k, end, gain in ((1, b, cg), (KNEE, 1, ca)):
        if k == 1 and not both:
            tables.append(None)
            info.append(None)
            continue
        curve = table(k, end, remaining/((2 if both else 1)*gain), cap)
        encoded, stored, shift = pack_curve(curve)
        info.append(dict(offset=len(data)//8, count=len(stored.ends), gain=gain,
                         interpolation=curve.error, storage=shift))
        tables.append(stored)
        data.extend(encoded)
    total = cg*(tables[0].error if both else 0) + ca*tables[1].error
    if total > budget:
        raise Unsupported("storage exceeded budget")
    return Plan(b, *tables, total), bytes(data), info


HEADER = """StructuredBuffer<float4> pixels : register(t0);
RWStructuredBuffer<float4> outputPixels : register(u0);
cbuffer Size : register(b0) { uint width; uint height; uint2 pad; };
static const float K[5]={.0625,.25,.375,.25,.0625};
float4 fetch(int2 p) {
    int2 n=int2(width,height);
    int2 q=((p%n)+n)%n;
    return pixels[q.y*width+q.x];
}
"""
LOOKUP = """StructuredBuffer<float2> knots : register(t1);
float lookupCurve(float x, uint lo, uint hi) {
    [loop] while (hi-lo>1u) {
        uint mid=lo+(hi-lo)/2u;
        if (knots[mid].x<x) lo=mid;
        else hi=mid;
    }
    float2 a=knots[lo], b=knots[hi];
    precise float t=saturate((x-a.x)/(b.x-a.x));
    precise float y=a.y+(b.y-a.y)*t;
    return saturate(y);
}
"""
MAIN = """[numthreads(8,8,1)]
void main(uint3 id:SV_DispatchThreadID) {
    if(id.x>=width || id.y>=height) return;
    int2 p=int2(id.xy);
    outputPixels[id.y*width+id.x]=resolveDetail(fetch(p),direct(p));
}
"""


def shaders(info, *, lookup=LOOKUP, call=None):
    raw = TEMPLATE.read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != REVISION:
        raise Unsupported("review changed Detail template before emitting")
    text = raw.decode("utf8")
    body = text[text.index("static const float D"):text.index("POINT(SmoothCS)")]
    body = body[:body.index("float4 fetch")] + body[body.index("float luma"):]
    trial = body
    for item, arg, old, factor in zip(info, ("abs(y)", "variance"),
            ("y/(1+abs(y))", "variance/(variance+.0025)"), ("sign(y)*", ""), strict=True):
        if item is None:
            continue
        lo = item["offset"]
        hi = lo+item["count"]-1
        if trial.count(old) != 1:
            raise Unsupported("curve site missing")
        expr = call(item, arg) if call else f"lookupCurve({arg},{lo}u,{hi}u)"
        trial = trial.replace(old, factor+expr)
    return (HEADER+body+MAIN).encode(), (HEADER+lookup+trial+MAIN).encode()


def bundle(bound=1, budget="1/20000", cap=65536):
    plan, raw, info = curves(bound, budget, cap)
    reference, trial = shaders(info)
    files = {"reference.hlsl": reference, "detail.hlsl": trial, "knots.bin": raw}
    cert = dict(version=1, template=REVISION, domain=plan.bound, budget=number(budget),
                error_real_with_storage=plan.error, gpu_arithmetic_proven=False,
                curves=info, sha256={k: sha256(v).hexdigest() for k, v in files.items()})
    files["detail.json"] = (json.dumps(cert, default=str, indent=2, sort_keys=True)+"\n").encode()
    return files


def verify(folder, **params):
    for name, expected in bundle(**params).items():
        if (Path(folder)/name).read_bytes() != expected:
            raise Unsupported("replay mismatch: "+name)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--bound", default="1")
    parser.add_argument("--budget", default="1/20000")
    args = parser.parse_args()
    opts = dict(bound=args.bound, budget=args.budget)
    files = bundle(**opts)
    args.folder.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        (args.folder/name).write_bytes(data)
    verify(args.folder, **opts)
