"""Check coverage and generate a side-by-side report from run.py output."""
import json
from pathlib import Path
from statistics import median
import sys


def report(out):
    rows = list(map(json.loads,(out/'results.jsonl').read_text().splitlines()))
    keys = ['0-0','1-0','2-0','3-0','0-3','0-7','3840-0','7680-0']
    expected = {(k,key) for k in range(261,301) for key in keys[:6 if k%5 else 8]}
    if len(rows)!=len(expected) or {(r['k'],r['key']) for r in rows}!=expected:
        raise ValueError('Incomplete or duplicate run')
    md = ['|Phase|Operation|Passed|Faster in both rounds|Max abs error|4K saved ms|8K saved ms|',
          '|---|---|---:|---:|---:|---:|---:|']
    html = ['<!doctype html><meta charset=utf-8><title>261–300</title>',
            '<style>body{background:#222;color:white;font:16px system-ui}img{max-width:48%}a{color:skyblue}</style>',
            '<p>Baseline left, candidate right. Each pair shows black then white backgrounds. Click to enlarge.</p>']
    for k in range(261,301):
        group = [r for r in rows if r['k']==k]
        saved = {r['key']:round(r['saved'],6) for r in group}
        passed = sum(r['passed'] for r in group)
        fast = sum(r['passed'] and min(r['rounds'])>0 for r in group)
        peak = max(r['regions']['full']['maximum'] for r in group)
        name = group[0]['name']
        md.append(f"|{k}|{name}|{passed}/{len(group)}|{fast}|{peak:.4g}|{saved.get('3840-0','')}|{saved.get('7680-0','')}|")
        html.append(f'<h2>{k} {name}</h2>')
        for r in group:
            key = r['key']
            html.append(f"<h3>{key} · passed {r['passed']} · saved {r['saved']:.6f} ms</h3>")
            for suffix in ('','-crop'):
                for label in ('base',k):
                    file = f'{label}-{key}{suffix}.png'
                    if not (out/file).is_file():
                        raise FileNotFoundError(file)
                    html.append(f'<a href="{file}"><img loading="lazy" src="{file}" alt="{label}"></a>')
                html.append('<br>')
    (out/'index.html').write_text('\n'.join(html),encoding='utf8')
    (out/'summary.md').write_text('\n'.join(md)+'\n',encoding='utf8')
    for group in [[r for r in rows if r['key'][:4] not in ('3840','7680')],
                  *[[r for r in rows if r['key']==key] for key in keys[-2:]]]:
        print(len(group),sum(r['passed'] for r in group),sum(min(r['rounds'])>0 for r in group),
              max(r['regions']['full']['maximum'] for r in group),
              [median(r['median'][i] for r in group) for i in [1,2]],median(r['saved'] for r in group))
    print('review',[(r['k'],r['key']) for r in rows if not r['passed']])


if __name__=='__main__':
    report(Path(sys.argv[1]))
