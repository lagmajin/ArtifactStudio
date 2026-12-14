"""Summarize the measured cases and check the affine error prediction."""
from pathlib import Path
import json

data=json.loads(Path(__file__).with_name('results.json').read_text())
for w in (257,3840,7680):
    cases=[data['results'][f'{w}-{effect}'] for effect in ('veil','exposure','sharp','soft','blur')]
    for scale in ('80','50'):
        values=[c['variants']['field'+scale]['loss'] for c in cases[2:]]
        print(w,scale,'affine loss spread (percentage points)',100*(max(values)-min(values)))
    if w==257:
        continue
    for case in cases:
        v=case['variants']
        ref=v[case['exact']]
        field=v['field50']
        def wins(name):
            return all(a<b for p,q in zip(v[name]['runsMeanP95ms'],ref['runsMeanP95ms'])
                       for a,b in zip(p,q))
        print(w,case['exact'],case['selected']['10'],
              *[round(x,4) for x in (ref['meanMs'],field['meanMs'],
                100*(1-field['meanMs']/ref['meanMs']),
                max(r[1] for r in field['runsMeanP95ms']),
                *(100*v[k]['loss'] for k in ('color50','delta50','field50','field80')),
                max(field['peakRGBA']),field['regions']['line']['rmse'])],
              wins('field50'),wins('field80'))
