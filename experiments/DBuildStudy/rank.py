from pathlib import Path
import collections as c,statistics as st,re,os
root=Path.cwd()
os.chdir('out/build/x64-Debug-WideSlocTrial')
t=c.defaultdict(list)
for l in open('.ninja_log'):
 a=l.strip().split('\t')
 if len(a)==5:t[a[3]].append((int(a[1])-int(a[0]))/1000)
d={};p={};r=c.defaultdict(set);s={};b={}
for repo in ['ArtifactCore','Artifact']:
 for f in Path(repo).rglob('CXX.dd'):
  for l in f.read_text().replace(chr(92),'/').replace('$ ','~').splitlines():
   if not l.startswith('build '):continue
   h,_,u=l.partition(': dyndep')
   o=h.split()[1]
   if not o.endswith('.obj'):continue
   d[o]=set(i for i in u.split() if i.endswith('.pcm'))
   s[o]=root/repo/o.split('.dir/')[-1][:-4].replace('~',' ')
   if '.pcm' in h:
    k=h.split()[-1];p[k]=o;b[k]=Path(k).stat().st_size/2**20 if Path(k).exists() else 0
for o,ds in d.items():
 for k in ds:r[k].add(o)
rev={v:k for k,v in p.items()}
def reach(k):
 a=set();q=[k]
 while q:
  for o in r[q.pop()]-a:
   a.add(o)
   if o in rev:q.append(rev[o])
 return a
def tm(o):return st.median(t[o]) if t[o] else 0
def name(k):return Path(k).stem
import csv,json
out=Path(__file__).resolve().parent
impl=c.defaultdict(set)
for o in d:
 if o in rev or not s[o].exists():continue
 m=re.search(rb"^\s*module\s+([\w.]+)\s*;",s[o].read_bytes(),re.M)
 if m:
  for k in d[o]:
   if name(k)==m[1].decode():impl[k].add(o)
def rows():
 for k,o in sorted(p.items()):
  z=reach(k)
  yield [k,str(s[o].relative_to(root)),len(r[k]),len(z),round(b[k],3),round(tm(o),3),len(impl[k]),round(sum(map(tm,impl[k])),3),round(sum(map(tm,z)),2)]
def write(file,head,data):
 with (out/file).open('w',newline='',encoding='utf8') as f:
  w=csv.writer(f,lineterminator="\n");w.writerow(head.split());w.writerows(data)
write('modules.csv','pcm source direct downstream MiB interface_s impl_count impl_s downstream_s',rows())
write('edges.csv','object imports_pcm',((o,k) for o in sorted(d) for k in sorted(d[o])))
groups={
 'Frame':'Frame.(Position|Rate|Time|Range|Offset)',
 'Image':'Image.ImageF32x4_RGBA',
 'ID':'Utils.Id',
 'Unicode':'Utils.String.UniString',
 'Vector':'Math.(Vec|Quaternion|Matrix4x4)',
 'Bezier':'Math.(Bezier.*|Interpolate|Noise|Random|RandomStream)',
 'ColorMath':'Color.(ACES|Conversion|GamutConversion|Luminance|TransferFunction|Lab|XYZ|BlendMode|Float)',
 'ColorTransform':'ImageProcessing.ColorTransform.*',
 'Mask':'Artifact.Mask.Path|Artifact.Widgets.LayerEditor.Geometry',
 'Rasterizer':'Artifact.Effect.Rasterizer.*',
 'Correction':'Artifact.Effect.ColorCorrection.*',
 'Shape':'Shape.(Path|Group|Layer)-Impl',
 'Audio':'Audio.Effect.*',
}
def metrics(label,ks):
 a={p[k] for k in ks};i=set().union(*(impl[k] for k in ks))
 return [label,len(a),len(set().union(*(r[k] for k in ks))-a),len(set().union(*(reach(k) for k in ks))-a),round(sum(b[k] for k in ks),2),round(sum(map(tm,a)),2),len(i),round(sum(map(tm,i)),2)]
data=[]
for label,pat in groups.items():
 ks=[k for k in p if re.fullmatch(pat.replace(".",r"\.").replace(r"\.*",".*"),name(k))]
 data.append(metrics(label,ks))
write('groups.csv','group pcms direct downstream MiB pcm_compile_s impl_count impl_compile_s',data)
for x in data:print(*x)
for repo in ['ArtifactCore/','Artifact/']:
 a=[o for o in d if o.startswith(repo)]
 print(repo,len(a),sum(tm(o) for o in a)/3600,sum(b.get(rev.get(o),0) for o in a)/1024,sum(tm(o) for o in a if o not in rev),sum(o in rev for o in a))
print(len(p),sum(map(len,d.values())),sum(tm(o) for v in impl.values() for o in v))
