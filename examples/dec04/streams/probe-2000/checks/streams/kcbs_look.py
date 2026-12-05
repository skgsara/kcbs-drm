import subprocess, numpy as np
P='/home/user/kcbs-drm/work/streams/probe-2000/streams/kcbs'
for seq in [1796396600,1796397300,1796398000]:
    raw=subprocess.run(['ffmpeg','-v','error','-i',f'{P}/index{seq}.ts','-f','f32le','pipe:1'],capture_output=True).stdout
    x=np.frombuffer(raw,np.float32).reshape(-1,2)
    L,R=x[:,0].astype(float),x[:,1].astype(float)
    print(seq,'n',len(x),'rmsL %.1f dB rmsR %.1f dB  L-R rms %.1f dB  peak %.4f'%(10*np.log10(np.mean(L**2)),10*np.log10(np.mean(R**2)),10*np.log10(np.mean((L-R)**2)+1e-30),np.abs(x).max()))
    m=(L+R)/2; m=m[4800:4800+48000*5]
    S=np.abs(np.fft.rfft(m*np.hanning(len(m))))**2; f=np.fft.rfftfreq(len(m),1/48000)
    top=np.argsort(S)[-8:][::-1]
    print('  top spectral bins (Hz, rel dB):',[(round(f[i],1),round(10*np.log10(S[i]/S.sum()),1)) for i in top])
    # energy distribution by octave
    for lo,hi in [(0,100),(100,500),(500,2000),(2000,6000),(6000,12000),(12000,24000)]:
        k=(f>=lo)&(f<hi); print('   %5d-%5d Hz: %.1f%%'%(lo,hi,100*S[k].sum()/S.sum()),end='')
    print()
