"""Preview the first predicted partial word in its original single-IQ listening timeline."""
import argparse
from pathlib import Path
import numpy as np
import soundfile as sf
from predict import digest, read, save


def audition(source, candidate, dest):
    seal=read(candidate/'seal.json')
    with np.load(candidate/'signed.npz',allow_pickle=False) as data:
        native, values=data['native_words'], data['signed']
    assert seal['signed_sha256']==digest(candidate/'signed.npz')
    report=read(source/'report.json')
    assert report['iq_sha256']==seal['input']
    item,=report['speech']['files']
    assert digest(source/item['file'])==seal['source_speech']
    first=item['first_native_tick']*20+item['first_slot']
    center=int(native[np.flatnonzero(values.any(axis=1))[0]])
    with sf.SoundFile(source/item['file']) as f:
        assert f.samplerate==32000
        lo,hi=max(first,center-25),min(first+len(f)//640,center+26)
        f.seek((lo-first)*640)
        before=f.read((hi-lo)*640,dtype='int16').reshape(-1,640)
    subset=(native>=lo)&(native<hi)&values.any(axis=1)
    after=before.copy()
    local=native[subset]-lo
    assert not before[local].any()
    after[local]=values[subset]
    dest.mkdir(exist_ok=True,parents=True)
    result=dict(single_input=report['iq_sha256'],partial_seal=seal['signed_sha256'],source_wav=item['sha256'],
                first_word=lo,end_word_exclusive=hi,estimated_native_words=native[subset].tolist(),
                altered_samples=int(np.count_nonzero(after!=before)),sample_rate=32000)
    for name,x in [('before',before),('after',after)]:
        p=dest/f'{name}.flac'
        sf.write(p,x.ravel(),32000,subtype='PCM_16')
        y,sr=sf.read(p,dtype='int16')
        assert sr==32000
        np.testing.assert_array_equal(x.ravel(),y)
        result[name+'_sha256']=digest(p)
    save(dest/'receipt.json',result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('source','candidate','dest'):
        p.add_argument(key,type=Path)
    args=p.parse_args()
    audition(args.source,args.candidate,args.dest)
