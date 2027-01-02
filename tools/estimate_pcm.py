"""Read-only PCM inventory. Run from ArtifactStudio with Python and NetworkX 3.6.
See docs/analysis/PCM_GROUP_ESTIMATE_2026-12-28.md for model limitations.
"""
from pathlib import Path
import os, json, re, collections as c
B=Path('out/build/x64-Debug-Agent-Clang24SLOC')
def scan():
    allpcm={}
    current={}
    for root,dirs,files in os.walk(B):
        for f in files:
            p=Path(root)/f
            if f.endswith('.pcm'):
                allpcm[str(p.resolve())]=p.stat().st_size
            if f=='CXXModules.json':
                for m,item in json.loads(p.read_bytes()).get('modules',{}).items():
                    if 'bmi' in item:
                        current[str(Path(item['bmi']))]=m
    src={}
    impl=c.defaultdict(set)
    consumers=c.Counter()
    for repo in ['ArtifactCore','Artifact']:
        for root,dirs,files in os.walk(repo):
            dirs[:]=[x for x in dirs if x not in ['.git','out','build','third_party','libs']]
            for f in files:
                if not f.endswith(('.cpp','.cppm','.ixx','.cc','.mpp')):continue
                p=Path(root)/f
                s=p.read_text('utf8',errors='replace')
                ids=set(re.findall(r'(?m)^[ \t]*(?:export\s+)?import\s+([\w.:]+)\s*;',s))
                consumers.update(ids)
                match=re.search(r'(?m)^[ \t]*(export\s+)?module\s+([\w.:]+)\s*;',s)
                if not match:continue
                m=match[2]
                ids={m.split(':')[0]+i if i.startswith(':') else i for i in ids}
                if not match[1]:
                    impl[m].update(ids)
                    continue
                inc=re.findall(r'(?m)^\s*#\s*include\s*[<"]([^>"]+)',s)
                src[m]=[p.as_posix(),sorted(ids),inc,len(s),bool(re.search(r'\b(?:W_OBJECT|Q_OBJECT|Q_GADGET)\s*[(\s]',s)),bool(re.search(r'(?m)^\s*export\s+import',s))]
    return allpcm,current,src,{m:sorted(v) for m,v in impl.items()},consumers
def headers(a,b,s):
    out={}
    for p in a:
        m=b.get(p)
        if m not in s:continue
        src=Path(s[m][0])
        dep=Path(p).parent/(str(Path(*src.parts[1:]))+'.obj.ddi.d')
        if dep.exists():
            out[m]=[x.strip(' \\').replace('\\ ',' ') for x in dep.read_text(errors='ignore').splitlines()[2:] if x.strip(' \\')]
    return out

import networkx as nx
import csv, itertools
from argparse import ArgumentParser

def family(m,path):
    parts=Path(path).parts
    area='/'.join(parts[2:-1])
    if m.startswith('Audio.Effect.'): return 'Audio.Effect'
    if m.startswith('Artifact.Audio.Effects.'): return 'Audio/Effects'
    if m.startswith('Artifact.Effect.Rasterizer.'): return 'Effects/Rasterizer'
    if m.startswith('Artifact.Effect.'): return area if area!='Effects' else 'Effects/Other'
    if m.startswith('Core.AI.') and 'Description' in m: return 'AI/Descriptions'
    if area=='AI':
        for name,pattern in [('Inference','Segmenter|Detector|Recognizer|Processing'),('Agents','Agent|Llama'),('Automation','Automation'),('Tools','Mcp|Tool|Command')]:
            if re.search(pattern,m):return area+'/'+name
    if area=='Widgets':
        for name,pattern in [('LayerEditor','LayerEditor'),('Audio','Audio'),('Timeline','Timeline|DopeSheet|Keyframe|CurveEditor'),('Composition','Composition'),('Asset','Asset|Project|ClipBuffer'),('Theme','Theme|Style|Palette'),('Text','Text|Font'),('Shortcuts','Shortcut|ContextMenu')]:
            if re.search(pattern,m):return area+'/'+name
        return ''
    return area or m.rpartition('.')[0]

def estimate(a,b,s,i,u,h,dest):
    sizes={b[p]:v for p,v in a.items() if b.get(p) in s}
    targets={b[p]:Path(p).parent.name for p in a if b.get(p) in s}
    graph=nx.DiGraph()
    graph.add_nodes_from(s)
    for m,v in s.items():
        for dep in set(v[1])|set(i.get(m,[])):
            if dep in s and dep!=m: graph.add_edge(m,dep)
    dag=nx.condensation(graph)
    ids=dag.graph['mapping']
    buckets=c.defaultdict(list)
    h={k:set(v) for k,v in h.items()}
    for m in sorted(sizes):
        path,imports,inc,length,qt,export=s[m]
        if (not h.get(m) or ':' in m or export or len(dag.nodes[ids[m]]['members'])>1
            or u.get(m,0)>20 or sizes[m]<2**20 or sizes[m]>90*2**20
            or re.search(r'(^|\.)(Base|Abstract|Manager|Factory|Impl|Interface|Core|Registry|Context)$',m)): continue
        fam=family(m,path)
        if not fam: continue
        repo=path.split('/')[0]
        buckets[repo,targets[m],fam].append(m)
    def overlap(x,y):
        return len(h[x]&h[y])/max(len(h[x]),len(h[y]))
    def score(x,y):
        j=set(s[x][1]); k=set(s[y][1])
        return overlap(x,y)+.15*len(j&k)/max(1,len(j|k))
    def safe(nodes):
        return all(not nx.has_path(dag,ids[x],ids[y]) for x,y in itertools.permutations(nodes,2))
    def contract(nodes):
        base=ids[nodes[0]]
        for m in nodes[1:]:
            nx.contracted_nodes(dag,base,ids[m],copy=False,self_loops=False)
    rows=[]
    audio=[x.split() for x in ['BassTreble HighLowPass ParametricEQ DCBlocker Tone Spectrum',
        'Compressor DeEsser Expander TransientShaper BitCrusher TapeSaturation',
        'StereoMixer StereoWidener Chorus Phaser Vibrato Tremolo',
        'Delay PingPongDelay Reverb PlateReverb SpringReverb Waveform']]
    used=set()
    for key,items in sorted(buckets.items(),key=lambda kv:(kv[0][2]!='Audio.Effect',kv[0])):
        repo,target,fam=key
        pending=sorted(items,key=lambda m:-sizes[m])
        while pending:
            x=pending.pop(0)
            group=[x]
            if fam=='Audio.Effect':
                group=next(['Audio.Effect.'+v for v in g] for g in audio if x.split('.')[-1] in g)
                if not set(group)<=set(items) or not safe(group): continue
                group.sort(key=lambda m:-sizes[m])
                pending=[m for m in pending if m not in group]
            else:
                for y in sorted(pending,key=lambda y:-score(x,y)):
                    if len(group)==6: break
                    if min(overlap(y,z) for z in group)<.55 or sizes[y]<sizes[x]*.38:continue
                    if safe(group+[y]):
                        group.append(y)
                        pending.remove(y)
            if len(group)<2:continue
            assert not used.intersection(group)
            used.update(group)
            contract(group)
            base=sum(sizes[m] for m in group)
            common=sum(sizes[y]*overlap(group[0],y) for y in group[1:])
            sim=min(overlap(x,y) for x,y in itertools.combinations(group,2))
            risk=any(s[m][4] or u.get(m,0)>8 for m in group) or fam.startswith(('Widgets','Layer','Project','Composition','Render','Service','Timeline','Application','Tool','Menu'))
            tier='C' if risk or sim<.7 else 'A' if (fam.startswith(('Effects/','Audio.Effect','Audio/Effects','ImageProcessing/','AI/Descriptions','Graphics/Effect')) and sim>=.8) else 'B'
            if fam=='Audio.Effect':tier='A'
            if fam=='Audio.Effect':
                measured=[36234936,34233708,34285264,34508212]
                common=base-measured[next(j for j,g in enumerate(audio) if group[0].split('.')[-1] in g)]
            rows.append([tier,repo,fam,target,len(group),base,round(common),round(sim,3),max(u.get(m,0) for m in group),' '.join(group)])
    assert nx.is_directed_acyclic_graph(dag)
    rows.sort(key=lambda r:(r[0],-r[6]))
    def savings(r,offset):
        return round(r[6]*(1 if r[2]=='Audio.Effect' else {'A':.8,'B':.65,'C':.45}[r[0]]+offset))
    print('matched dependencies',len(h),'public modules with PCM',len(sizes))
    with open(dest,'w',encoding='utf8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('tier repo family target count bytes overlap_or_audio_bytes min_overlap max_importers modules low_bytes mid_bytes high_bytes'.split())
        w.writerows(r+[savings(r,t) for t in [-.2,0,.2]] for r in rows)
    for label in ['ArtifactCore','Artifact','ArtifactWidgets','dc-bench']:
        vals=[v for p,v in a.items() if Path(p).relative_to(B.resolve()).parts[0]==label]
        print(label,len(vals),sum(vals))
    for level in ['A','AB','ABC']:
        for repo in ['ArtifactCore','Artifact','both']:
            selected=[r for r in rows if r[0] in level and repo in (r[1],'both')]
            print(level,repo,len(selected),sum(r[4] for r in selected),sum(r[5] for r in selected),[round(sum(savings(r,t) for r in selected)/2**30,3) for t in [-.2,0,.2]])
if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('output')
    opts=parser.parse_args()
    if not B.is_dir(): parser.error('Debug Agent build tree missing')
    data=scan()
    estimate(*data,headers(*data[:3]),opts.output)
