from wide import *
from verify import vs, qt, sdk, link
import hashlib, os

batches={'TemporalDigital':['Raster1','Raster2','Raster3','Raster14'],
         'Motion':['Raster4','Raster5','Raster6','Raster7'],
         'Surface':['Raster8','Raster9','Raster10','Raster11'],
         'Context':['Raster12','Raster13','Raster15'],
         'Grading':['Color1','Color2','Color3','Color4','Color5']}

def members(batch):
    return [m for g in batches[batch] for m in groups[g]]

def probe(batch,v):
    bindings=([(name(g),g) for g in batches[batch]] if v=='new' else [(m,m) for m in members(batch)])
    stem=batch+v+'Probe'
    text=(lab/'probe.inc').read_text()
    if batch=='Grading':
        # This setter is declared but lacks a linkable definition in the baseline.
        text=text.replace('if constexpr(requires(T& v){v.setPreset(1);})',
            'if constexpr(std::is_same_v<T,BlackAndWhiteEffect>) {} else if constexpr(requires(T& v){v.setPreset(1);})')
    text=text.replace('        auto src=frame(pass==2?1:0);',(lab/'detail.inc').read_text())
    text=text.replace('    fx.setContext(ctx);\n    bool changed',"""    fx.setContext(ctx);
    if constexpr(requires(T& v){v.setMixAmount(.7f);}) fx.setMixAmount(.7f);
    bool changed""")
    text=text.replace('// IMPORTS','\n'.join(f'import {key};' for key,_ in bindings))
    text=text.replace('// TESTS','\n'.join(
        f'if(!check<{classes[m]}>("{classes[m]}",file)) return 2;' for m in members(batch)))
    text=text.replace('    return changed;', '    return true;')
    text=text.replace('    std::puts("");','    std::puts(""); std::fflush(stdout);')
    src=out/(stem+'.cpp')
    src.write_text(text,newline='\n')
    compile_one('Raster1',['Artifact.Effect.Rasterizer.Feedback'],False,src,stem,bindings)

def link_probe(batch,v):
    stem=batch+v+'Probe'
    stems=(batches[batch] if v=='new' else members(batch))
    stems=[stem]+stems+[m+v for m in members(batch) if (m,False) in sources]
    objects=[out/(s+'.obj') for s in stems]
    if batch=='Context':
        objects.extend(Path('Artifact/CMakeFiles/ArtifactAppRuntime.dir')/p for p in
            ['include/Translation/TranslationManager.ixx.obj','src/Translation/TranslationManager.cpp.obj'])
    dirs=[vs/'Insiders/VC/Tools/MSVC/14.51.36231/lib/x64',sdk/'ucrt/x64',sdk/'um/x64',qt/'lib','ArtifactCore','bin/Debug']
    libs=next(line.split(' = ',1)[1] for line in ninja.splitlines()
              if line.startswith('  LINK_LIBRARIES = ') and 'ArtifactEffectContract.lib' in line)
    dependencies=[]
    for token in re.findall(r'"[^"]+"|[^ ]+',libs.replace('$:',':').replace('$ ',' ')):
        lib=token.strip('"')
        if not lib.endswith('.lib') or 'ArtifactEffects' in lib: continue
        if Path(lib).is_file() or Path(lib).name==lib: dependencies.append('"'+lib+'"')
    rsp=out/(stem+'Links.rsp')
    rsp.write_text('\n'.join(dict.fromkeys(dependencies)))
    exe=out/(stem+'.exe')
    with (out/(stem+'.link.log')).open('wb') as log:
        sp.run([link,'/out:'+str(exe),'/subsystem:console','/opt:ref',
            *['/libpath:'+str(p) for p in dirs],*objects,'@'+str(rsp),'Artifact/ArtifactGpuFoundation.lib'],
            stdout=log,stderr=sp.STDOUT,check=True)
    data=out/(stem+'.bin')
    result=sp.check_output([exe,data],timeout=120,env=dict(os.environ,OPENCV_LOG_LEVEL="ERROR"))
    (out/(stem+'.txt')).write_bytes(result)
    assert data.stat().st_size==len(members(batch))*3*32*16*4*4
    return result,data.read_bytes()

def check(batch):
    old=link_probe(batch,'old')
    new=link_probe(batch,'new')
    if old!=new:
        stride=3*32*16*4*4
        mismatched=[m for j,m in enumerate(members(batch))
                    if old[1][stride*j:stride*(j+1)]!=new[1][stride*j:stride*(j+1)]]
        raise ValueError((batch,'type or pixels differ',mismatched))
    lines=old[0].decode().splitlines()
    if len(lines)!=len(members(batch)): raise ValueError(batch+' incomplete')
    with (out/(batch+'.csv')).open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow('module class bytes alignment default_changed alternate_changed shifted_changed sha256'.split())
        stride=3*32*16*4*4
        for j,(m,line) in enumerate(zip(members(batch),lines)):
            if line.split()[0]!=classes[m]: raise ValueError(line)
            writer.writerow([m,*line.split(),hashlib.sha256(old[1][j*stride:(j+1)*stride]).hexdigest()])
    unchanged=[line.split()[0] for line in lines if line.endswith(' 0 0 0')]
    print(batch,len(lines),len(old[1]),hashlib.sha256(old[1]).hexdigest(),unchanged,flush=True)

def report():
    rows=[]
    for g,ms in groups.items():
        def size(items,ext):
            return sum((out/(m+'.'+ext)).stat().st_size for m in items)
        a,b=size(ms,'pcm'),size([g],'pcm')
        row=[g,targets[g].name,len(ms),a,b,a-b]
        for v in ('old','new'):
            stems=(ms if v=='old' else [g])+[m+v for m in ms if (m,False) in sources]
            row.append(size(stems,'obj'))
        rows.append(row+[' '.join(ms)])
    for key in ['Raster','Color','']:
        selected=[row for row in rows if row[0].startswith(key)]
        totals=[sum(row[i] for row in selected) for i in range(2,8)]
        print(key,len(selected),totals,[round(v/2**20,2) for v in totals[1:]],round(100*totals[3]/totals[1],2))
    with (out/'sizes.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('group target count old_pcm new_pcm saved_pcm old_obj new_obj modules'.split())
        w.writerows(rows)

if __name__=='__main__':
    todo=[k for k in batches if k in sys.argv] or list(batches)
    for b in todo:
        for v in ['old','new']:
            if 'probe' in sys.argv or 'probe-'+v in sys.argv:probe(b,v)
        if 'check' in sys.argv:check(b)
    if 'report' in sys.argv:report()
