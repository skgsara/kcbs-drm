import numpy as np, sys
def read192(path):
    w=np.fromfile(path,dtype='<u2')
    sync=[];i=0;N=len(w)
    while i<N:
        s=w[i]; n=w[i+1]
        if s not in (0x6b21,0x6b20): raise ValueError('bad sync at %d: %x'%(i,s))
        sync.append(s==0x6b21); i+=2+n
    return np.array(sync)
if __name__=='__main__':
    for p in sys.argv[1:]:
        g=read192(p)
        print(p, 'slots',len(g),'good',g.sum(), '%.1f%%'%(100*g.mean()))
        # per 19.2 s window = 960 slots
        nw=len(g)//960
        fr=g[:nw*960].reshape(nw,960).mean(1)
        print(' windows',nw,'>=20%%: %d'%(fr>=0.2).sum())
        print(' ', ' '.join('%.0f'%(100*x) for x in fr))
        # run lengths of good
        d=np.diff(np.r_[0,g.astype(int),0]); st=np.where(d==1)[0]; en=np.where(d==-1)[0]; rl=en-st
        print(' good runs',len(rl),'median len',np.median(rl),'p90',np.percentile(rl,90),'max',rl.max())
