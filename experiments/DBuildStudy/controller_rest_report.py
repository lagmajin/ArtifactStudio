from controller_rest import *
from statistics import median
log=[l.split('\t') for l in Path('.ninja_log').read_text().splitlines()]
def symbols(files):
    text=sp.check_output(['llvm-nm','--defined-only',*files],text=True,errors='replace')
    return set(re.findall(r' T (\?\w+@Artifact@@Y\S+)',text))
def compare(old,new):
    oldfiles=[]
    rows=[]
    for n in old:
        pcm=base/(mod+'-'+n+'.pcm')
        obj=base/(str(path(n))+'.obj')
        assert (root/'Artifact'/path(n)).stat().st_mtime<pcm.stat().st_mtime
        oldfiles.append(obj)
        samples=[(int(z[1])-int(z[0]))/1000 for z in log if len(z)==5 and z[3]==pcm.as_posix()]
        rows.append([n,0,median(samples),pcm.stat().st_size,obj.stat().st_size])
        print(n,samples)
    dest=work/'new'
    current=[json.loads((dest/(n+'.json')).read_text()) for n in new]
    assert all(r[1]==0 for r in current)
    for data in (rows,current):
        print(sum(r[2] for r in data),sum(r[3] for r in data)/2**20,sum(r[4] for r in data))
    before=symbols(oldfiles)
    after=symbols([dest/(n+'.obj') for n in new])
    print('functions',len(before),len(after),'difference',before^after)
    assert before==after
    return rows,current
compare(parts[:4],['Drawing','LayerDrawing'])
if (work/'new/Impl.json').exists():
    rows,current=compare(parts,['Drawing','LayerDrawing','Impl'])
    for data,folder,ids in [(rows,'current',c.names),(current,'split',c.names+['Operations'])]:
        data=data+[json.loads((out/folder/(k+'.json')).read_text()) for k in ids]
        print(folder,sum(r[2] for r in data),sum(r[3] for r in data)/2**20,sum(r[4] for r in data))
