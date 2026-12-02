"""Test whether the observed Korean numeric phrase follows an acoustic segment when moved."""
from pathlib import Path
import sys

import numpy as np
import onnxruntime as ort
import soundfile as sf

import recognize as engine


def main():
    root=engine.FOLDERS['fleurs']
    seal=engine.read(root/'frozen.json')
    row,=[r for r in seal['utterances'] if r['prompt_id']=='1566']
    start,end=row['start_sample'],row['end_sample']
    rate=seal['sample_rate']
    if rate!=32000:
        raise ValueError('unexpected playback rate')
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=1
    opts.inter_op_num_threads=1
    session=ort.InferenceSession(str(engine.checked(engine.WORK/'model.onnx',engine.MODEL)),opts,providers=['CPUExecutionProvider'])
    vocab={val:key for key,val in engine.read(engine.checked(engine.WORK/'vocab.json',engine.VOCAB)).items()}
    initial=round(204.72*rate)-start
    final=round(205.80*rate)-start
    origin=slice(initial,final)
    alternative=slice(initial+4*rate,final+4*rate)
    ramp=(1-np.cos(np.linspace(0,np.pi,rate//50)))/2
    weight=np.ones(final-initial)
    weight[:len(ramp)]=ramp
    weight[-len(ramp):]=ramp[::-1]
    listen=engine.WORK/'listening'
    listen.mkdir(exist_ok=True)
    results={}
    for arm in ('clean','stock','baseline','waveform'):
        audio=engine.checked(root/seal['files'][arm]['path'],seal['files'][arm]['sha256'])
        with sf.SoundFile(audio) as f:
            f.seek(start)
            utterance=f.read(end-start)
            f.seek(round(203.5*rate))
            excerpt=f.read(4*rate,dtype='int16')
        path=listen/f'fleurs-1566-{arm}.wav'
        sf.write(path,excerpt,rate,subtype='PCM_16')
        items={'original':utterance}
        if arm in ('baseline','waveform'):
            muted=utterance.copy()
            muted[origin]*=1-weight
            swapped=utterance.copy()
            swapped[origin]=(1-weight)*utterance[origin]+weight*utterance[alternative]
            swapped[alternative]=(1-weight)*utterance[alternative]+weight*utterance[origin]
            items.update(muted=muted,swapped=swapped)
        part={}
        for key,signal in items.items():
            hyp=engine.recognize(session,vocab,signal,rate)
            words=[(a+start/rate,b+start/rate,w) for a,b,w in hyp['words']]
            near=[r for r in words if any(abs((r[0]+r[1])/2-t)<=1.1 for t in (205.3,209.3))]
            def matches(query,clock):
                return any(w==query and abs((a+b)/2-clock)<=.30 for a,b,w in words)
            part[key]=dict(labels_sha256=hyp['labels_sha256'],nearby_tokens=near,
                           percent_at_original=matches('퍼센트가',205.45),percent_at_shift=matches('퍼센트가',209.45),
                           eighty_at_original=matches('팔십',204.95),eighty_at_shift=matches('팔십',208.95))
        results[arm]=dict(source_sha256=engine.digest(audio),listening_excerpt_sha256=engine.digest(path),conditions=part)
    engine.save(Path(sys.argv[1]),dict(protocol_sha256=engine.digest(Path(__file__).with_name('localization-protocol.md')),
                                      prompt_id='1566',model_sha256=engine.MODEL,selected_post_hoc=True,arms=results))


if __name__=='__main__':
    main()
