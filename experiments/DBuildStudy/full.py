from light import *
study=out/'full'
study.mkdir(exist_ok=True)
clients={}
other={}
for p in sorted((root/'Artifact/src/Widgets/Render').glob(prefix+'*.cpp')):
    n=p.stem[len(prefix):]
    if n in [*c.names,*parts[2:]]:continue
    a=remap(c.original(n))
    (clients if 'import :Impl;' in a else other)[n]=a
assert len(clients)==21
def run(tag,n,a,sources,flags='',retry=True):
    d=study/tag
    d.mkdir(exist_ok=True)
    f=d/((n or 'Main')+'.cpp')
    obj=f.with_suffix('.obj')
    result=f.with_suffix('.json')
    maps={}
    for k in [*sources,*parts[:4],*c.names]:
        for l in (c.settings(k) if tag=="common" and k in sources else settings(k))[1].splitlines():
            if l.startswith('-fmodule-file='):
                key=l.split('=')[1].strip('"')
                if not key.startswith(mod+':'):maps[key]=l
    for key,path1 in [('Operations',out/'split'),('Drawing',work/'new'),('Impl',dest/('after' if tag=='base' else 'light'))]:
        if key!='Impl' or 'import :Impl;' in a:
            maps[key]='-fmodule-file="'+mod+':'+key+'='+str(path1/(mod+'-'+key+'.pcm'))+'"'
    rsp=(c.settings(sources[0]) if tag=="common" else settings(sources[0]))[0]+' /I"'+str((root/'Artifact/src/Widgets/Render'))+'" '+flags+'\n'+'\n'.join(maps.values())
    if retry and result.exists() and not json.loads(result.read_text())[1] and f.read_text(encoding='utf8')==a and f.with_suffix('.rsp').read_text()==rsp:return
    f.write_text(a,encoding='utf8',newline='\n')
    f.with_suffix('.rsp').write_text(rsp)
    print('start',tag,f.stem,flush=True)
    t=time.perf_counter()
    rc=sp.call(['clang-cl','/nologo','/w','@'+str(f.with_suffix('.rsp')),'/c',f,'/Fo'+str(obj)])
    row=[f.stem,rc,round(time.perf_counter()-t,3),0,obj.stat().st_size if not rc else 0]
    print(row,flush=True)
    result.write_text(json.dumps(row))
if sys.argv[1]=='base':
    for n,a in clients.items():
        if n!='ViewNavigation':run('base',n,a,[n])
    for n,a in other.items():run('common',n,a,[n])
def migrate(return_chunks=False):
    basecode=private[:private.index(view[view.index('namespace Artifact {'):])]
    head,body=basecode.split('namespace Artifact {',1)
    gmf,imports=head.split('module '+mod+';')
    facades=[]
    chunks=[]
    for n,a in clients.items():
        pre,payload=a.split('module '+mod+';')
        for line in pre.splitlines():
            if line.startswith('#include') and line not in gmf.splitlines():gmf+=line+'\n'
        im,b=payload.split('namespace Artifact {',1)
        for line in im.splitlines():
            if line.startswith('import ') and line not in imports.splitlines():imports+=line+'\n'
        role=(n or 'Main')+'Access'
        fields=set()
        def access(m):
            holder,key=m.groups()
            if key.endswith('_'):
                fields.add(key)
                return role+'::'+key+'('+holder+')'
            return 'operations('+holder+').'+key
        b=re.sub(r'((?:weakOwner->)?\bimpl_|\bjobImpl|\bimpl)\s*->\s*(\w+)',access,b)
        b=b.replace('CompositionRenderController::Impl::','ControllerRuntime::')
        b=re.sub(r'\bImpl::','ControllerRuntime::',b)
        b=b.replace('endSession(*impl_)','endSession(operations(impl_))')
        b=b.replace('new Impl()','makeControllerStorage()').replace('delete impl_;','releaseControllerStorage(impl_);')
        if fields:
            facades.append('struct '+role+' {\n'+''.join(
                '  static decltype(auto) '+key+'(CompositionRenderControllerImpl* p) { return (operations(p).'+key+'); }\n'
                for key in sorted(fields))+'};\n')
        chunks.append('\nnamespace Artifact {'+b+'\n')
    body=body.replace('class CompositionRenderControllerImpl :','class CompositionRenderControllerImpl {\npublic:\n  class Runtime :').replace('using Impl = CompositionRenderControllerImpl;', 'using Impl = Runtime;')
    close=body.rindex('};',0,body.index('bool isDesignWorkspace(',body.index('void renderPartialRegion(')))+2
    body=body[:close]+"""
private:
  Runtime runtime_;
  friend Runtime& operations(CompositionRenderControllerImpl*);
};
using ControllerRuntime = CompositionRenderControllerImpl::Runtime;
ControllerRuntime& operations(CompositionRenderControllerImpl* p) {return p->runtime_;}
CompositionRenderControllerImpl* makeControllerStorage(){return new CompositionRenderControllerImpl();}
void releaseControllerStorage(CompositionRenderControllerImpl* p){delete p;}
"""+''.join(facades)+body[close:].replace('CompositionRenderControllerImpl::','ControllerRuntime::')
    code=gmf+'module '+mod+';'+imports+'namespace Artifact {'+body+''.join(chunks)
    return (code,chunks) if return_chunks else code
if sys.argv[1] in ('unified','nav','emit'):
    a=migrate()
    if sys.argv[1]=='emit':
        (study/'check.cpp').write_text(a,encoding='utf8',newline='\n')
    elif sys.argv[1]=='nav':
        assert a.count('std::clamp(scale, 0.25f, 1.0f)')==1
        run('new','ChangedNavigation',a.replace('std::clamp(scale, 0.25f, 1.0f)','std::clamp(scale, 0.26f, 1.0f)'),['Impl',*clients])
    else:run('new','Unified',a,['Impl',*clients])

if sys.argv[1]=='audit':
    def symbols(objs):
        txt=sp.check_output(['llvm-nm',*objs],text=True,errors='replace')
        return set(re.findall(r' T (\S+)',txt)),set(re.findall(r' U (\S+)',txt))
    def controller(s):
        return {i for i in s if re.match(r'^\?(?:\w+@|\?[01])CompositionRenderController@Artifact@@',i)}
    def records(paths):
        rows=[json.loads(p.read_text()) for p in paths]
        assert all(r[1]==0 for r in rows)
        return sum(r[2] for r in rows),sum(r[3] for r in rows),sum(r[4] for r in rows)
    baseline=[study/'base'/((n or 'Main')+'.json') for n in clients if n!='ViewNavigation']
    old=baseline+[dest/'after'/(k+'.json') for k in ['Impl','ViewClient',*groups]]
    new=[study/'new/Unified.json']+[dest/'light'/(k+'.json') for k in ['Impl',*groups]]
    common=[study/'common'/(n+'.json') for n in other]+[out/'split'/(k+'.json') for k in ['Operations',*c.names]]+[work/'new'/(k+'.json') for k in ['Drawing','LayerDrawing']]
    a,u=symbols([p.with_suffix('.obj') for p in old])
    b,v=symbols([p.with_suffix('.obj') for p in new])
    print('methods',len(controller(a)),len(controller(b)),list(controller(a)^controller(b))[:3])
    assert controller(a)==controller(b)
    assert not controller(v-b)-controller(u-a)
    for fn in ['appendHistory','busyFrame','maskLock','clearOnion','lookupSurface','selectionBounds']:
        assert any(x.startswith('?'+fn+'@Artifact@@') for x in v&b)
    s=migrate()
    assert s==(study/'new/Unified.cpp').read_text(encoding='utf8')
    assert not re.search(r'\bimpl_\s*->|\bImpl::|CompositionRenderController::Impl\b',s)
    print('access',s.count('static decltype(auto)'),len(clients))
    for k,ls in [('remaining',baseline),('old',old),('new',new),('common',common)]:print(k,records(ls))
    log=[l.split('\t') for l in Path('.ninja_log').read_text().splitlines() if l.split('\t')[3:4]==[str(base/'include/Widgets/Render'/(prefix+'.ixx.obj')).replace('\\','/')]]
    t=(int(log[-1][1])-int(log[-1][0]))/1000
    size=(base/(mod+'.pcm')).stat().st_size
    for ls in [old,new]:
        elapsed,pcm,obj=records(common+ls)
        print('total',elapsed+t,(pcm+size)/1048576, t,size)
if sys.argv[1]=='edits':
    for name,variant,n in [('ViewEdit','after','ChangedNavigation'),('HistoryOld','after','ChangedDraw'),('HistoryNew','light','ChangedDraw')]:
        f=dest/variant/(n+'.cpp')
        target=study/(name+'.obj')
        start=time.perf_counter()
        sp.run(['clang-cl','/nologo','/w','@'+str(f.with_suffix('.rsp')),'/c',f,'/Fo'+str(target)],check=True)
        row=[name,0,round(time.perf_counter()-start,3),0,target.stat().st_size]
        print(row,flush=True)
        target.with_suffix('.json').write_text(json.dumps(row))
