"""Build a local comparison from a completed gamut.py run."""
import json
import sys
from pathlib import Path
from statistics import median

LOOKS = {0:'Neutral',5:'Combined',16:'Vibrance',28:'Compression',
         30:'Clip',31:'Chroma fit',32:'Shoulder',33:'Red protection',
         34:'Max ratio',35:'Vibrance fit'}


def main(folder):
    rows = [json.loads(line) for line in (folder/'summary.jsonl').read_text().splitlines()]
    cases = {(r['p'],r['t'],r['k']):r for r in rows}
    keys = {(p,t,k) for p in range(4) for t in (0,3,7) for k in LOOKS}
    if set(cases)!=keys or len(rows)!=len(keys):
        raise ValueError('Incomplete or duplicate measurements')
    print('passed',sum(r['passed'] for r in rows),'of',len(rows))
    html = ['<!doctype html><meta charset=utf-8><title>SDR comparison</title>',
            '<style>body{background:#181818;color:white;font:16px system-ui}table{border-spacing:10px}td{text-align:right}img{max-width:72vw}th{position:sticky;top:0;background:#222}</style>',
            '<h1>SDR comparison</h1><p>Moving frames show black and white backgrounds. Angles in degrees. Fractions in percent. Face crop on black.</p>']
    for k,name in LOOKS.items():
        group = [r for r in rows if r['k']==k]
        face = cases[0,0,k]['metrics']['face']
        print(k,name,'max error',format(max(r['maximum'] for r in group),'.4g'),
              'median saved',format(median(r['saved'] for r in group),'.4g'),
              'face',face['angle'],'Y',round(face['median_y'],4))
    for p,t in sorted({(p,t) for p,t,k in keys}):
        html.append(f'<h2>Photo {p} / t={t}</h2>')
        for region in (['face','full'] if p==0 else ['full']):
            html.append(f'<h3>{region}</h3><table><tr><th>Look<th>Check<th>Outside<th>Black<th>White<th>Y<th>Gradient<th>Angle 50 / 95<th>N<th>Preview</tr>')
            for k,name in LOOKS.items():
                r = cases[p,t,k]
                m = r['metrics'][region]
                fields = [f'{k} {name}', 'pass' if r['passed'] else 'review']
                fields.extend(f'{100*m[f]:.3f}' for f in ('out_of_range','black','white'))
                fields.extend(f'{m[f]:.5f}' for f in ('median_y','gradient'))
                fields.extend([' / '.join(f'{a:.3f}' for a in m['angle'] or []) or '-',str(m['angle_count'])])
                stem = 'face' if region=='face' else p
                file = f'{stem}-{k}-{t}.png'
                if not (folder/file).is_file():
                    raise FileNotFoundError(file)
                fields.append(f'<a href="{file}"><img loading="lazy" src="{file}" alt="{name}"></a>')
                html.append('<tr>'+''.join(f'<td>{f}</td>' for f in fields)+'</tr>')
            html.append('</table>')
    (folder/'index.html').write_text('\n'.join(html),encoding='utf8')


if __name__=='__main__':
    main(Path(sys.argv[1]))
