from compare_mixed import *
data=json.loads((folder/'results.json').read_text())
repeat={}
for key,group in data.items():
    for name,r in group.items():
        mid=np.median(np.array(r['gpu']).reshape(2,24),axis=1)
        if max(mid)<1.5*min(mid):continue
        repeat[key+name]=[]
        for i in range(3):
            g,w,m,sha=execute(folder/key,key[:2],int(key[2:]),*cases[name],name+'extra'+str(i))
            if sha!=r['sha256']:raise ValueError(name)
            print(key,name,i,np.median(g),flush=True)
            repeat[key+name].append(g)
(folder/'repeat.json').write_text(json.dumps(repeat,indent=2)+'\n')
