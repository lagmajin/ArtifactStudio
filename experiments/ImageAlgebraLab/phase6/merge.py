from evaluate import Path,json,np,digest,read,display,lab

base=json.loads(Path("metrics.json").read_text())
control=json.loads(Path("controls/metrics.json").read_text())
for mode in ("tile","first","half","guard"):
    assert base["small"][mode]==control["small"][mode]
doc=dict(base=base,controls=control,extreme={},full={},reuse={},worst={},hashes={})
for v in (4097,100000):
    rows={}
    for l in Path(f"controls/hdr-{v}.txt").read_text().splitlines()[1:]:
        k,*args=l.split()
        if k=="nonfinite":
            rows[args[0]]=dict(nonfinite=int(args[1]))
        else:
            _,name,same,rgb,a,rms,x,y=args
            if name not in rows:
                rows[name]=dict(identical=bool(int(same)),maxRGB=float(rgb),maxAlpha=float(a))
    assert len(rows)==9 and rows["tile"]["identical"]
    doc["extreme"][v]=rows
for w in (257,3840,7680):
    full={}
    p=Path(f"full-{w}.txt")
    doc["hashes"][p.name]=digest(p)
    for line in p.read_text().splitlines()[1:]:
        name,same,*values=line.split()
        rgb,alpha,tr,ta,*disp=map(float,values)
        assert len(disp)==4
        full[name]=dict(identical=bool(int(same)),rgb=rgb,alpha=alpha,temporalRGB=tr,
                        temporalAlpha=ta,display=max(disp),blackWhite0Minus6=disp)
        if w==257:
            ref=np.stack([read("reference",t) for t in (16,17)])
            out=np.stack([read(name,t) for t in (16,17)])
            check=[np.abs(display(ref,b,s)-display(out,b,s)).max() for s in (1.,1/64) for b in (0,1)]
            assert np.allclose(disp,check,atol=1e-10,rtol=0)
    assert len(full)==8 and full["tile"]["identical"]
    doc["full"][w]=full

modes=base["small"].keys()
for n in modes:
    q=base["small"][n]
    fields=("rgb","alpha","display","temporalRGB","temporalAlpha")
    scores={k:q["peaks"][k] for k in fields}
    same=q["identical"]
    if n!="reference":
        for r in doc["full"].values():
            for k in fields: scores[k]=max(scores[k],r[n][k])
            same &= r[n]["identical"]
    for r in base["large"].values():
        same &= r["check"][n]["identical"]
        for k in ("rgb","alpha"): scores[k]=max(scores[k],r["check"][n][k])
    doc["worst"][n]=dict(**scores,identical=same)

for w in (3840,7680):
    p=Path(f"reuse-{w}.txt")
    doc["hashes"][p.name]=digest(p)
    r={}
    for line in p.read_text().splitlines()[1:]:
        n,_,*times=line.split()
        t=np.array(times,dtype=float)
        assert len(t)==200 and np.isfinite(t).all() and (t>0).all()
        r[n]=[round(float(v),6) for v in (np.median(t),np.sort(t)[189],t.mean())]
    assert len(r)==9
    doc["reuse"][w]=r
    print(w)
    for n in modes:
        storage={"half":1,"halfSep":1,"tent":1,"guard":2,"convertSep":3}.get(n,0)
        row=doc["worst"][n]
        print(n,storage,int(row["identical"]),*(row[k] for k in fields),*base["large"][str(w)]["msMedianP95MeanMax"][n][1:3])
    for name,times in r.items():
        period=int(name[-1]) if name[-1].isdigit() else 0
        source=name[:-1] if period else name
        print(name,list(modes).index(source),period,*times[1:3])
for p in (lab/"full.inc",lab/"Precision.hpp",lab/"select.cpp",Path("full.cpp"),Path("reuse.cpp")):
    doc["hashes"][p.name]=digest(p)
Path("results.json").write_text(json.dumps(doc,indent=2)+"\n",newline="\n")
