"""Read Frame benchmark results and compare tests including all failed assertions."""
from pathlib import Path
from statistics import median
import subprocess
import re
import json

folder = Path(__file__).resolve().parents[2] / 'out/build/x64-Debug-WideSlocTrial/frame-study'
rows = json.loads((folder/'results.json').read_text())
assert len(rows) == 3
baseline = None
for mode in ['current', 'clean', 'hybrid']:
    path = folder/mode
    times = [row[mode]['times'] for row in rows]
    sizes = rows[-1][mode]['sizes']
    assert all(row[mode]['sizes']==sizes for row in rows)
    print(mode, 'MiB', sum(sizes.values())/2**20, {k:round(v/2**20,3) for k,v in sizes.items()})
    for tag in ['', '.ixx', '.cpp', 'D']:
        seconds = [sum(t for k,t in run.items() if k.endswith(tag)) for run in times]
        print(tag or 'total', round(median(seconds),4), [round(x,4) for x in seconds])
    objs = [path/(f'Frame{n}.{ext}.obj') for n in sizes for ext in ['ixx','cpp']]
    print('obj MiB', (sum(x.stat().st_size for x in objs) + ((path/'frame.obj').stat().st_size if mode=='hybrid' else 0))/2**20)
    symbols = subprocess.check_output(['llvm-nm','--defined-only',*objs],text=True,errors='replace')
    members = {m for m in re.findall(r' T (\?\S+)',symbols) if re.match(r'^\?(?:\?\w|[^@]+@)Frame(?:Rate|Time|Offset|Position|Range)(?:Offset)?@ArtifactCore@@',m)}
    print('method symbols',len(members))
    if baseline is None:
        baseline=members
    assert baseline and members==baseline, members^baseline
    if not (path/'test.json').exists():
        continue
    doc=json.loads((path/'test.json').read_text(encoding='utf8'))
    cases={(s['name'],t['name']):t.get('failures',[]) for s in doc['testsuites'] for t in s['testsuite']}
    print('tests',len(cases),'failed',doc['failures'],[n for (_,n),v in cases.items() if v])
    if mode=='current':
        reference=cases
    else:
        assert reference==cases
