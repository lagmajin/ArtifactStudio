"""Run after foundation.py bench and verify."""
from pathlib import Path
from statistics import median
import json
import re
import subprocess

base=Path(__file__).resolve().parents[2]/'out/build/x64-Debug-WideSlocTrial/foundation-study'
rows=json.loads((base/'results.json').read_text())
assert len(rows)==3
reference=None
cases=None
for mode in ('current','clean','hybrid'):
    folder=base/mode
    data=[r[mode] for r in rows]
    sizes=data[-1]['sizes']
    assert all(d['sizes']==sizes for d in data)
    def seconds(suffix):
        return [sum(t for k,t in d['times'].items() if k.endswith(suffix)) for d in data]
    def fmt(x):
        return round(x,4)
    print(mode, 'times',list(map(fmt,seconds(''))),'median',fmt(median(seconds(''))))
    print('PCM MiB',fmt(sum(sizes.values())/2**20),'object MiB',fmt(data[-1]['obj']/2**20))
    for k,v in sizes.items():
        name=Path(k).name
        print(k,'MiB',fmt(v/2**20),'interface s',fmt(median(seconds(name+'.ixx'))),'impl s',fmt(median(seconds(name+'.cpp'))))
    print('ixx cpp D', *(fmt(median(seconds(s))) for s in ('.ixx','.cpp','D')))
    objs=[folder/(k+'.obj') for k in data[-1]['times'] if k!='D']
    symbols=subprocess.check_output(['llvm-nm','--defined-only',*objs],text=True,errors='replace')
    members={m for m in re.findall(r' T (\?\S+)',symbols) if re.match(r'^\?(?:\?\w|[^@]+@)(?:Id|ImageF32x4_RGBA|UniString)@ArtifactCore@@',m)}
    print('method symbols',len(members))
    if reference is None:reference=members
    assert members and reference==members, members^reference
    if (folder/'test.json').exists():
        doc=json.loads((folder/'test.json').read_text(encoding='utf8').replace('foundation-study' + chr(92)*2 + mode + chr(92)*2,'').replace('foundation-study/'+mode+'/',''))
        results={(s['name'],t['name']):t.get('failures',[]) for s in doc['testsuites'] for t in s['testsuite']}
        print('tests',len(results),'failed',doc['failures'],[n for (_,n),v in results.items() if v])
        if cases is None:cases=results
        assert cases==results
    else:
        print('test.json missing')
