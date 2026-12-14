"""Inspect the 257x131 glow intermediate captured by probe.cpp."""
from pathlib import Path
import numpy as np

out=Path(__file__).resolve().parents[3]/'output/ImageAlgebraLab/phase156_160'
a=np.fromfile(out/'g32.bin',np.float32).reshape(131,257,4)
b=np.fromfile(out/'g16.bin',np.float16).reshape(a.shape)
assert np.isfinite(a).all() and np.isfinite(b).all()
nearest=a.astype(np.float16)
truncated=np.where(np.abs(nearest.astype(np.float32))>np.abs(a),
                   np.nextafter(nearest,np.float16(0)),nearest)
print('range',a.min(),a.max(),'nearest differences',np.count_nonzero(b!=nearest),
      'toward zero differences',np.count_nonzero(b!=truncated),
      'max error',np.abs(a-b).max())
