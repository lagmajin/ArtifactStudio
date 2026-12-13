"""Use one capture per frame, outside performance measurements, at 257x131."""
from pathlib import Path
import subprocess
import numpy as np
import json
from evaluate import sha

modes = ("gRef","gInline","gTile","gSep","fRef","fInline","fTile","fFrozen")
history = None
rows = []
for t in range(60):
    subprocess.run(["./sequence.exe","257","131","64",str(t)],check=True,stdout=subprocess.DEVNULL)
    files = [Path("257x131_64_"+name+".raw") for name in modes]
    frames = np.stack([np.fromfile(p,dtype="<f4").reshape(131,257,4) for p in files])
    assert np.isfinite(frames).all()
    hashes = [sha(p) for p in files]
    matches = [hashes[j]==hashes[j//4*4] for j in range(8)]
    diff = frames.astype(np.float64)-frames[[0,0,0,0,4,4,4,4]]
    temporal = None if history is None else np.abs(diff-history).max(axis=(1,2,3)).tolist()
    rows.append(dict(t=t,hash=hashes,match=matches,peak=np.abs(diff).max(axis=(1,2,3)).tolist(),temporal=temporal))
    history=diff
summary = dict(modes=modes,matched=np.sum([r["match"] for r in rows],axis=0).tolist(),
               maxDeltaError=np.max([r["temporal"] for r in rows[1:]],axis=0).tolist(),
               peak=np.max([r["peak"] for r in rows],axis=0).tolist(),
               shaderRunner=sha(Path("sequence.cpp")))
print(summary)
Path("temporal.json").write_text(json.dumps(dict(summary=summary,frames=rows),indent=2)+"\n",newline="\n")
