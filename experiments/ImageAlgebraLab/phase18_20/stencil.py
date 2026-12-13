"""Lower a finite linear RGB stencil to one cooperative group. Alpha is copied."""
from fractions import Fraction
from collections import defaultdict

def lower(expr,ch):
    if expr=="input":
        return [(0,0,Fraction(1))]
    if not isinstance(expr,list) or not expr:
        raise ValueError("expected a stencil")
    op,*args=expr
    if op=="sum" and args:
        return [(x,y,Fraction(scale)*k) for scale,node in args for x,y,k in lower(node,ch)]
    if op=="shift":
        offsets,node=args
        if len(offsets)!=3 or any(type(d)!=int or abs(d)>16 for d in offsets):
            raise ValueError("integer RGB offsets only")
        return [(x+offsets[ch],y,k) for x,y,k in lower(node,ch)]
    if op not in ("box","disk"):
        raise ValueError("not a linear stencil")
    r,node=args
    if type(r)!=int or not 0<=r<=8:
        raise ValueError("invalid radius")
    taps=[(x,y) for y in range(-r,r+1) for x in range(-r,r+1)
          if op=="box" or x*x+y*y<=r*r]
    child=lower(node,ch)
    if len(child)*len(taps)>4096:
        raise ValueError("expansion too large")
    return [(x+i,y+j,k/len(taps)) for i,j in taps for x,y,k in child]

def compile_expression(expr):
    maps=[]
    raw=0
    for ch in range(3):
        terms=lower(expr,ch)
        raw+=len(terms)
        table=defaultdict(Fraction)
        for x,y,k in terms:
            table[x,y]+=k
        maps.append({p:k for p,k in table.items() if k})
    coords={(0,0)}.union(*maps)
    xs,ys=zip(*coords)
    left,top=min(xs),min(ys)
    w,h=16+max(xs)-left,16+max(ys)-top
    if w*h*16>32768:
        raise ValueError("group memory budget")
    code=[f"groupshared float4 buf[{w*h}];",
          "[numthreads(16,16,1)] void GeneratedCS(GR){",
          f"    for(uint n=lane;n<{w*h};n+=256)",
          f"        buf[n]=src(int2(g.xy*16)+int2(n%{w},n/{w})+int2({left},{top}));",
          "    GroupMemoryBarrierWithGroupSync();",
          "    if(any(id.xy>=Size)) return;",
          f"    uint b=lane/16*{w}+lane%16;",
          "    precise float3 z=0;"]
    for c,table in zip("rgb",maps):
        parts=defaultdict(list)
        for (x,y),k in table.items():
            parts[k].append((y-top)*w+x-left)
        for j,(k,indices) in enumerate(parts.items()):
            name=f"s{c}{j}"
            code.append(f"    precise float {name}=0;")
            for i in indices:
                code.append(f"    {name}+=buf[b+{i}].{c};")
            if abs(k.numerator)>2**24 or k.denominator>2**24:
                raise ValueError("coefficient outside supported range")
            code.append(f"    z.{c}+={name}*({k.numerator}.0/{k.denominator}.0);")
    code.extend([f"    Output[id.xy]=float4(z,buf[b+{-top*w-left}].a);","}"])
    return "\n".join(code)+"\n",dict(expr=expr,raw=raw,combined=sum(map(len,maps)),
            sharedBytes=w*h*16,extent=[w,h],dc=[str(sum(m.values())) for m in maps])
