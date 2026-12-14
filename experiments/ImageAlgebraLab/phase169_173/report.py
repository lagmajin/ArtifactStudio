from pathlib import Path
import json

out=Path(__file__).resolve().parents[3]/'output/ImageAlgebraLab/phase169_173'
results=json.loads((out/'summary.json').read_text())
for case in [0,1,2,8,9,10,3,4,5,6]:
    record=results[f'3840-{case}']
    m,p=record['p50_p95']
    rates=[100*record[k] for k in ('input','tiles','output')]
    print(f'|{case}|'+''.join(f'{v:.2f}%|' for v in rates)+
          ''.join(f'{m[i]:.3f}/{p[i]:.3f}|' for i in range(3))+
          ' / '.join(f'{v:.1f}' for v in m[3:])+'|')
