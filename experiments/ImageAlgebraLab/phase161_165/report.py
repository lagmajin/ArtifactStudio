from pathlib import Path
import json

root=Path(__file__).resolve().parents[3]/'output/ImageAlgebraLab'
data=json.loads((root/'phase161_165/summary.json').read_text())
baseline=root/'phase153_155/summary.json'
if baseline.exists():
    for width,old in json.loads(baseline.read_text()).items():
        assert data[width+'-0']['sha256']==old['sha256'],width
for key,row in data.items():
    if 'p50_p95_ms' not in row:
        continue
    print('|'+key+'|'+''.join(f"{row[k]*100:.2f}%|" for k in ('bright','skip4','skip8'))+
          ''.join(f'{m:.3f}/{p:.3f}|' for m,p in row['p50_p95_ms'].values()))
