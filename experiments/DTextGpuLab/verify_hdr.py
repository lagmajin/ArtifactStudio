from pathlib import Path
import numpy as np

def verify(out):
    streams={name:np.memmap(out/(name+'.raw'),mode='r',dtype='<f'+str(int(name[2:4])//8))
             for name in ['dx16','vk16','dx32','vk32','dx16_rne','vk16_rne']}
    offset=0
    worst=even=0
    for w,h in [(1,1),(257,131),(1920,1080)]:
        y,x=np.ogrid[:h,:w]
        for frame in range(6):
            index=x+17*y+29*frame
            # Identical indices have identical colors. Compute each once in double.
            indices=np.arange(index.max()+1)
            refs={}
            for bits in (16,32,0):
                rgba=np.zeros((len(indices),4))
                for step in range(4):
                    k=indices+11*step
                    a=(k%5)[:,None]/4.
                    color=np.column_stack([(k%4096)/1024.,(k%257-128)/256.,
                                           (k%31)/8.,np.ones(len(k))])
                    value=color*a+rgba*(1-a)
                    rounded=value.astype('f4' if bits==32 else 'f2')
                    if bits==16:
                        # Native store on this setup: step toward zero only on overshoot.
                        rounded=np.where(np.abs(rounded)>np.abs(value),
                                         np.nextafter(rounded,np.float16(0)),rounded)
                    rgba=rounded.astype('f8')
                refs[bits]=rgba
            worst=max(worst,np.abs(refs[16]-refs[32]).max())
            even=max(even,np.abs(refs[0]-refs[32]).max())
            end=offset+w*h*4
            for name,stream in streams.items():
                data=stream[offset:end].reshape(h,w,4)
                expected=refs[0 if name.endswith('_rne') else int(name[2:4])][index]
                if not np.array_equal(data,expected):
                    raise ValueError((name,w,h,frame,np.count_nonzero(data!=expected),
                                      np.abs(data-expected).max()))
            offset=end
        print(w,h,'verified both APIs and formats')
    if any(len(s)!=offset for s in streams.values()):
        raise ValueError('unexpected output length')
    print('pixels per configuration',offset//4,'max 16F vs 32F absolute error',worst,'explicit RNE',even)

if __name__=='__main__':
    verify(Path(__file__).resolve().parents[2]/'output/d-gpu/hdr')
