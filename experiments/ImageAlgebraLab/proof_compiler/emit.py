"""Reproducible shader bundle for the five-tap experiment. Run in scratch output."""
import hashlib
import json
from pathlib import Path
import struct
from compiler import Q, Unsupported
from fp32 import rn
from mixed import MIN32
from search import search

SIZE = (257, 131)
BOUND, BUDGET = 2, Q(1, 32768)
WEIGHTS = (2, 32768, 65533, 32768, 1)


def graph():
    nodes = [["Source", "x"]]
    acc = None
    for dx, n in zip(range(-2, 3), WEIGHTS, strict=True):
        nodes.append(["TranslateX", 0, dx])
        nodes.append(["Scale", len(nodes)-1, Q(n, 131072)])
        if acc is not None:
            nodes.append(["Add", acc, len(nodes)-1])
        acc = len(nodes)-1
    return nodes


def shader(program, size):
    w, h = size
    ops, roots = program
    lines = ["StructuredBuffer<float4> src : register(t0);",
             "RWStructuredBuffer<float4> dst : register(u0);",
             "[numthreads(8,8,1)] void main(uint3 p:SV_DispatchThreadID){",
             f" if(p.x>={w}u || p.y>={h}u) return;"]
    for i, (op, *args) in enumerate(ops):
        a = args[0]
        if op == "read":
            name, dx, dy, c = a
            if name != "x" or not (0 <= dx < w and 0 <= dy < h and 0 <= c < 4):
                raise Unsupported("single periodic source required")
            expr = f"src[((p.y+{dy}u)%{h}u)*{w}u+((p.x+{dx}u)%{w}u)].{'rgba'[c]}"
        elif op == "q":
            f = rn(a)
            if f and abs(f) < MIN32:
                raise Unsupported("subnormal constant")
            bits, = struct.unpack("<I", struct.pack("<f", float(f)))
            expr = f"asfloat(0x{bits:08x}u)"
        elif op in ("+", "*"):
            expr = f"r{a} {op} r{args[1]}"
        elif op == "ftz":
            expr = f"(abs(r{a}) < asfloat(0x00800000u)) ? 0.0f : r{a}"
        else:
            raise Unsupported("unsupported shader opcode")
        lines.append(f" precise float r{i} = {expr};")
    output = ",".join(f"r{i}" for i in roots)
    lines.extend([f" dst[p.y*{w}u+p.x]=float4({output});", "}"])
    return ("\n".join(lines)+"\n").encode("ascii")


def fixture():
    w, h = SIZE
    for y in range(h):
        for x in range(w):
            a = ((x+3*y) % 17)/16
            rgb = (2, 2, 2) if x == w//2 else ((x%65-32)/16, (y%33)/16, (x+y)%2)
            yield struct.pack("<4f", *(v*a for v in rgb), a)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bundle():
    source, proof, audit = search(graph(), SIZE, BOUND, BUDGET)
    files = {"source.hlsl": shader(source, SIZE),
             "trial.hlsl": shader(proof["program"], SIZE),
             "input.bin": b"".join(fixture())}
    cert = dict(version=1, graph=graph(), size=SIZE, source=source, proof=proof,
                audit=audit, hashes={k: digest(v) for k, v in files.items()})
    files["certificate.json"] = (json.dumps(cert, default=str, sort_keys=True, indent=2)+"\n").encode()
    return files, proof


def verify():
    files, proof = bundle()
    for name, expected in files.items():
        if Path(name).read_bytes() != expected:
            raise Unsupported("certificate replay mismatch: "+name)
    return proof


if __name__ == "__main__":
    files, _ = bundle()
    for name, data in files.items():
        Path(name).write_bytes(data)
    verify()
