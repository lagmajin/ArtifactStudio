"""Exercise dependency order, repeated operators and rejected input separately."""
from compare_fusion import *

def main():
    for args in [('16','fuse',''),('32','fuse','xyz'),('32','split','c'*8),('8','fuse','e')]:
        if not sp.run([folder/'fusion.exe',*args],cwd=folder,env=env).returncode:
            raise ValueError(args)
    for chain in ['egkca','eega']:
        for bits in [16,32]:
            expected=None
            for api in ['dx','vk']:
                base=folder/(api+str(bits))
                for mode in ['split','fuse']:
                    d=base/chain/mode
                    n=generate(d,api,bits,mode,chain)
                    import shutil
                    shutil.copy2(base/'split'/'validate.exe',d/'validate.exe')
                    _,_,digest=execute(d,api,bits,'single','check',n,True)
                    if not expected:
                        verify(d,bits,chain)
                        expected=digest
                    if digest!=expected:raise ValueError((chain,api,bits,mode))
            print(chain,bits,expected,flush=True)

if __name__=='__main__':main()
