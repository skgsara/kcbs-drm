"""Recognize complete sealed speech forecasts with a fixed, greedy Korean character CTC."""
import json
from hashlib import file_digest, sha256
from math import gcd
from pathlib import Path

import numpy as np
import onnxruntime as ort
from scipy.signal import resample_poly
import soundfile as sf
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FIELD = ROOT/'work/dec02-spectrum'
WORK = FIELD/'korean-ctc'
PROTOCOL = '86ee1e17fd02916eb72f2a1b1514a824a94657f6da6b359386724813ff20549c'
MODEL = '28c6af1c7c51e304d8fbc1bab4dce7adf9d979150741a4fc12f812ae2445fea0'
VOCAB = '3668f968b8fc10b35e5d958c68a0794f118f6a84433d4415e91f737bb1ffe798'
FOLDERS = {'kss':FIELD/'kss-readback-labelled','fleurs':FIELD/'korean-readback/bandwidth-control'}
HOP = 320
RECEPTIVE = 400


def digest(p):
    with p.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def checked(p,pin):
    if digest(p)!=pin:
        raise ValueError(f'different artifact: {p}')
    return p


def read(p):
    return json.loads(p.read_bytes())


def save(p,row):
    body = json.dumps(row,ensure_ascii=False,allow_nan=False,indent=2)+'\n'
    with p.open('x') as f:
        f.write(body)


def collapse(ids,vocab):
    """CTC repetition precedes blank removal. Word times span their nonblank characters."""
    previous = None
    characters = []
    for i,token in enumerate(ids):
        name = vocab[int(token)]
        if token!=previous and name!='[PAD]':
            characters.append([i,i,name])
        elif token==previous and name!='[PAD]':
            characters[-1][1]=i
        previous=token
    words,word=[],[]
    for a,b,name in [*characters,(0,0,'|')]:
        if name!='|':
            word.append((a,b,name))
        elif word:
            words.append([(word[0][0]*HOP+(RECEPTIVE-1)/2)/16000,
                          (word[-1][1]*HOP+(RECEPTIVE-1)/2)/16000,''.join(w[2] for w in word)])
            word=[]
    return words,sum(name=='[UNK]' for _,_,name in characters)


def prepared(audio,rate):
    div = gcd(rate,16000)
    return resample_poly(audio,16000//div,rate//div).astype('f4')


def recognize(session,vocab,wave,rate):
    sound = prepared(wave,rate)
    count = 1+(len(sound)-RECEPTIVE)//HOP
    labels = []
    for a in range(0,count,600):
        b=min(a+600,count)
        lo,hi=max(0,a-100),min(count,b+100)
        end=(hi-1)*HOP+RECEPTIVE if hi<count else len(sound)
        x=sound[lo*HOP:end]
        standardized=(x-x.mean())/np.sqrt(x.var()+1e-7)
        out,=session.run(['logits'],{'input_values':standardized[None]})
        if out.shape!=(1,hi-lo,len(vocab)) or not np.isfinite(out).all():
            raise ValueError('incorrect CTC output grid')
        labels.append(np.argmax(out[0,a-lo:b-lo],axis=1).astype('<i2'))
    ids=np.concatenate(labels)
    if len(ids)!=count:
        raise ValueError('dropped CTC frames')
    words,unknown=collapse(ids,vocab)
    return dict(native_seconds=len(wave)/rate,ctc_frames=len(ids),labels_sha256=sha256(ids.tobytes()).hexdigest(),
                unknown_characters=unknown,words=words)


def run():
    checked(HERE/'protocol.md',PROTOCOL)
    original=read(checked(WORK/'config.json','a9437e4af64756849d93431182ab0db083b211a1e918d4f8093dd8e85853fd4b'))
    frontend=read(checked(WORK/'preprocessor_config.json','60ca5a31e13f69ee2fbf147504c8676db5f6398fd7a6b12294341dff838edfcf'))
    vocabulary=read(checked(WORK/'vocab.json',VOCAB))
    vocab={i:s for s,i in vocabulary.items()}
    if len(vocab)!=1205 or vocab[original['pad_token_id']]!='[PAD]' or not frontend['do_normalize'] or frontend['sampling_rate']!=16000:
        raise ValueError('unexpected tokenizer or audio configuration')
    field=1; stride=1
    for k,s in zip(original['conv_kernel'],original['conv_stride'],strict=True):
        field+=(k-1)*stride; stride*=s
    if (field,stride)!=(RECEPTIVE,HOP):
        raise ValueError('unexpected CTC receptive field')
    test=[vocabulary[c] for c in ('가','가','[PAD]','가','|','|','나','[UNK]')]
    collapsed,unk=collapse(test,vocab)
    if [r[-1] for r in collapsed]!=['가가','나[UNK]'] or unk!=1:
        raise ValueError('CTC collapse identity failed')
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=1; opts.inter_op_num_threads=1
    session=ort.InferenceSession(str(checked(WORK/'model.onnx',MODEL)),opts,providers=['CPUExecutionProvider'])
    sources={}
    def process(key,audio,rate,pin):
        result=recognize(session,vocab,audio,rate)
        sources[key]=dict(wav_sha256=pin,**result)
        print('sealed',key,len(result['words']),flush=True)
    for name,folder in FOLDERS.items():
        seal=read(folder/'frozen.json')
        for arm in ('clean','stock','baseline','waveform'):
            record=seal['files'][arm]
            audio,rate=sf.read(checked(folder/record['path'],record['sha256']))
            if rate!=32000 or audio.shape!=(seal['samples'],):
                raise ValueError('invalid authored waveform clock')
            process(f'{name}-{arm}',audio,rate,record['sha256'])
    radio=read(ROOT/'examples/receiver-control/estimated-speech/waveform-scores.json')
    for kind,name,pin in [('drm','receiver-waveform/estimated-speech/estimate-001.wav',radio['wav_sha256']),('am','comparison/6100.wav',radio['am_sha256'])]:
        wave,rate=sf.read(checked(FIELD/'simulcast-validation'/name,pin))
        for a in (57,95):
            if kind=='drm':
                cut=wave[a*rate:(a+19)*rate]
            else:
                grid=(a-5.26-326/12800)*rate+np.arange(19*rate)
                cut=np.interp(grid,np.arange(len(wave)),wave)
            process(f'{kind}-{a}',cut,rate,pin)
    save(WORK/'tokens.json',dict(protocol_sha256=PROTOCOL,predictor_sha256=digest(Path(__file__)),model_sha256=MODEL,
                                 vocabulary_sha256=VOCAB,runtime=ort.__version__,sources=sources))


if __name__=='__main__':
    with threadpool_limits(limits=1):
        run()
