"""Pair a gate-passing IQ click track with the unaltered, sample-aligned receiver WAV."""
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.io import wavfile

from measure import DEST, FIELD,HERE,OUT, SECTIONS, check,read,save,sha


def run():
    fixed=read(HERE/'results.json')
    learned_path=HERE/'learned-performance.json'
    learned=read(learned_path)['results'] if learned_path.is_file() else {}
    tracks={}
    for name,(group,start,ref,n) in SECTIONS.items():
        choices=[(source,rows[name]) for source,rows in [('fixed',fixed['performance']),('learned',learned)]
                 if name in rows and rows[name]['drum_timing_attributed']]
        if not choices:continue
        method,record=choices[0]
        meta=fixed['query']['rows'][name]
        native=FIELD/'programme-listening'/DEST[group]
        r=read(native/'report.json')
        item=r['music']['files'][0]
        rate,a=wavfile.read(check(native/item['file'],meta['pcm_wav_sha256']))
        clicks=record['clicks']
        c,rate2=sf.read(check(HERE/clicks['file'],clicks['sha256']),dtype='int16')
        assert rate==rate2==32000 and c.shape==(n*640,) and a.dtype==np.int16
        path=(OUT/(name+'-query.npz') if method=='fixed' else OUT/'studio'/(name+'-forecast.npz'))
        with np.load(path) as z:
            mask=z['eligible'] if method=='fixed' else z['mask']
            np.testing.assert_array_equal(c.reshape(n,640).any(1),z['hits'])
        idx=np.flatnonzero(mask)
        runs=np.split(idx,np.flatnonzero(np.diff(idx)!=1)+1)
        candidates=[v for v in runs if len(v)>=600]
        if not candidates:continue
        first=int(candidates[0][0])
        s=round(start*32000)+640*first
        signal=np.column_stack([a[s:s+600*640], c[first*640:(first+600)*640]])
        path=HERE/(name+'-music-and-clicks.flac')
        sf.write(path,signal,32000,subtype='PCM_16')
        verified,sr=sf.read(path,dtype='int16')
        np.testing.assert_array_equal(verified,signal)
        assert sr==32000
        tracks[name]=dict(method=method,source_iq=meta['iq_sha256'],listening_wav=meta['pcm_wav_sha256'],
            clicks_sha256=clicks['sha256'],selected_first_native_word=meta['native_first']+first,
            seconds=12.,elapsed_start=start+first/50,query_clicks=int(c[first*640:(first+600)*640].reshape(-1,640).any(1).sum()),
            channels=['delivered single-IQ music WAV','registered IQ-only transient clicks'],file=path.name,sha256=sha(path))
    save(HERE/'listening.json',dict(reader=sha(__file__),selection='Earliest complete 12 seconds with full query context in each attributed panel; fixed detector first when both qualify.',tracks=tracks))
    report=HERE/'half-hop-results.json'
    if not report.is_file():return
    revised=read(report)
    guide={}
    for name,(group,start,_,words) in SECTIONS.items():
        row=revised['performance']['learned'][name]
        if not row['drum_timing_attributed']:continue
        info=revised['coverage']['rows'][name]
        frozen=OUT/'half-hop'
        item=read(frozen/(group+'-music.json'))['files'][0]
        rate,music=wavfile.read(check(frozen/group/item['file'],info['waveform']),mmap=True)
        clicks,sr=sf.read(check(HERE/row['clicks']['file'],row['clicks']['sha256']),dtype='int16')
        assert rate==sr==32000 and clicks.shape==(words*640,)
        with np.load(check(frozen/(name+'-queries.npz'),info['forecast'])) as q:
            mask=q['learned_mask']
            np.testing.assert_array_equal(clicks.reshape(-1,640).any(1),q['learned_hits'])
        idx=np.flatnonzero(mask)
        runs=np.split(idx,np.flatnonzero(np.diff(idx)!=1)+1)
        valid=[r for r in runs if len(r)>=600]
        if not valid:continue
        i=int(valid[0][0]); beg=(round(start*50)+i)*640
        audio=np.column_stack([music[beg:beg+600*640],clicks[i*640:(i+600)*640]])
        source=HERE/(name+'-revised-music-and-clicks.flac')
        sf.write(source,audio,32000,subtype='PCM_16')
        decoded,rate=sf.read(source,dtype='int16'); assert rate==32000
        np.testing.assert_array_equal(decoded,audio)
        guide[name]=dict(file=source.name,sha256=sha(source),source_iq=info['iq'],signed_music=info['waveform'],
             clicks_sha256=row['clicks']['sha256'],elapsed_start=start+i/50,first_native_word=info['native_first']+i,
             seconds=12.,channels=['revised single-IQ music','learned IQ-only onset clicks'])
    save(HERE/'revised-listening.json',dict(reader=sha(__file__),tracks=guide))


if __name__=='__main__':
    run()
