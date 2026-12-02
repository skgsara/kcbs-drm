"""Freeze held direct-field envelopes, their time rotation and all three signed waveforms."""
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from envelope import HERE,OUT,PIN,WORK,apply,checked,predict,read,save,sha,source_fields
from freeze import projection


def main():
    checked(HERE/'protocol.md',PIN)
    selection=read(HERE/'selection.json')
    modelpath=checked(OUT/'model.npz',read(HERE/'training.json')['model'])
    old=read(WORK/'mix-seal.json')
    sources={}
    with np.load(modelpath) as model:
        for name,item in old['files'].items():
            base=checked(WORK/f'{name}-selected-received.wav',item['arms']['received']['sha256'])
            fs,pcm=wavfile.read(base,mmap=True)
            assert fs==32000 and len(pcm)==item['timeline_words']*640
            native=projection(name)
            with np.load(native,allow_pickle=False) as z:
                coords=(20*z['ticks'].astype('i8')[:,None]+np.arange(20)).ravel()
                idx,x=source_fields(z['direct_octets'].reshape(-1,33),z['direct_octet_mask'].reshape(-1,33),coords)
            rows=coords[idx]-item['first_word']
            inside=(rows>=0)&(rows<len(pcm)//640)
            rows,x=rows[inside],x[inside]
            audible=pcm.reshape(-1,640)[rows].any(axis=1)
            rows, predicted=rows[audible],predict(x[audible],model)
            rotated=np.roll(predicted,len(rows)//2,axis=0)
            fields=OUT/f'{name}-fields.npz'
            np.savez_compressed(fields,first=item['first_word'],rows=rows,prediction=predicted,rotation=rotated)
            source=dict(projection=sha(native),baseline=sha(base),fields=sha(fields),words=len(rows),arms={})
            for arm,profile in [('received',predicted),('rotated',rotated)]:
                result,health=apply(pcm,rows,profile,selection['strength'])
                wav=OUT/f'{name}-{arm}.wav'
                wavfile.write(wav,fs,result)
                source['arms'][arm]=dict(sha256=sha(wav),**health)
            sources[name]=source
            print(name,len(rows),flush=True)
    save(HERE/'forecasts.json',dict(protocol=PIN,selection=sha(HERE/'selection.json'),strength=selection['strength'],
         model=sha(modelpath),extractor=sha(HERE/'envelope.py'),implementation=sha(Path(__file__)),sources=sources))


if __name__=='__main__':
    main()
