"""Measure frozen phase anchors against independent native and music references."""
from importlib.util import module_from_spec, spec_from_file_location
from tempfile import TemporaryDirectory
from pathlib import Path
import numpy as np
import soundfile as sf
from seal import HERE, SCRATCH, PEER_START, h

spec=spec_from_file_location('bass_origin_references',HERE.parent/'evaluate.py')
ref=module_from_spec(spec)
spec.loader.exec_module(ref)
import additional

NAMES=['3205','duet','solo','member','edogawa']


def music(name,ledger):
    entry=ledger[name]
    with np.load(h.artist.checked(SCRATCH/(name+'.npz'),entry['file'])) as z:
        waves={k:z[k] for k in ['anchored','quadrature']}
        first=int(z['grid'][0]);mask=z['received']
    if name in ('3205','duet','solo'):
        old=h.read(h.HERE/'forecasts.json')['forecasts'][name]
        with np.load(h.artist.checked(h.OUT/'forecasts'/old['file'],old['sha256'])) as z:
            waves['current']=z['corrected']
    else:
        root=h.OUT.parents[1]/'narrow-runtime'/name
        row,=h.read(root/'report.json')['music']['files']
        start=row['first_native_tick']*20+row['first_slot']
        with sf.SoundFile(root/row['file']) as f:
            f.seek((first-start)*640)
            waves['current']=f.read(len(mask)*640,dtype='int16').reshape(-1,640)
    return waves,first,mask


def score(waves,target,valid,ix):
    truth=ref.levels(target)
    return {k:float(np.sqrt(np.mean((ref.levels(y[ix])-truth)**2,axis=1))[valid].mean()) for k,y in waves.items()}


def sound(x,y):
    a=x.astype(float);b=y.astype(float)
    win=np.hanning(640)
    ax=np.fft.rfft(a*win,axis=1);bx=np.fft.rfft(b*win,axis=1)
    lo=slice(1,9)
    xa,xb=ax[:,lo].ravel(),bx[:,lo].ravel()
    norm=np.linalg.norm(xa)*np.linalg.norm(xb)
    return dict(identical_samples=int(np.sum(a==b)),total_samples=a.size,
                max_difference=int(abs(a-b).max()),rms_error=float(np.sqrt(np.mean((a-b)**2))),
                correlation=float(np.corrcoef(a.ravel(),b.ravel())[0,1]),
                bass_complex=float(np.vdot(xa,xb).real/norm),
                bass_magnitude=float(np.dot(abs(xa),abs(xb))/norm))


def main():
    ledger={k:h.read(SCRATCH/(k+'.json')) for k in NAMES}
    h.write(HERE/'forecasts.json',dict(inputs=ledger,code=h.digest(HERE/'anchor.py'),seal=h.digest(HERE/'seal.py'),
        protocol=h.digest(HERE/'protocol.md')))
    data={k:music(k,ledger) for k in NAMES}
    w,first,_=data['3205']
    hist=ref.history()
    panels={'historical':score(w,hist,ref.active(hist),slice(120,720))}
    with TemporaryDirectory() as tmp:
        tr=additional.load_historical(Path(tmp)/'full.npz')
    spans=[np.arange(1050,1100),np.arange(1350,1396)]
    for label,ids in zip(['1050-1100','1350-1396','pooled-extra'],[*spans,np.concatenate(spans)]):
        rows=additional.spectral_rows({k:y[tr['ids'][ids]-first] for k,y in w.items()},tr['pcm'][ids])
        panels[label]={k:float(v.mean()) for k,v in rows.items()}
    for label in ['duet','solo']:
        old,master,signed,stock,index,gain=ref.studio_master(label)
        w,first,received=data[label]
        n=len(received);cut=slice(index,index+n*640)
        target=stock[cut].reshape(-1,640)
        panels[label+'_stock_received']=score(w,target,ref.active(target)&received,slice(None))
        panels[label+'_stock_all']=score(w,target,ref.active(target),slice(None))
    m,_,_=data['member'];e,_,_=data['edogawa']
    peer={arm:{'same_clock':sound(m[arm][:400],e[arm][:400]),'plus_250_words':sound(m[arm][:400],e[arm][250:650])} for arm in m}
    old=h.read(h.HERE/'waveform-scores.json')['radio']
    expected={'historical':old['historical-3205']['arms']['corrected']['full_db'],
        'duet_stock_received':old['duet']['intact_stock']['arms']['corrected']['full_db'],
        'solo_stock_received':old['solo-primary-received']['intact_stock']['arms']['corrected']['full_db']}
    for k,v in expected.items():assert abs(v-panels[k]['current'])<.0001,(k,v,panels[k])
    for k,item in h.read(h.HERE/'additional-spans.json')['panels'].items():
        key='pooled-extra' if k=='pooled' else k
        assert abs(panels[key]['current']-item['errors_db']['corrected'])<.0001
    path=HERE/'nov27-anchored-12s.flac'
    wave=data['3205'][0]['anchored'][120:720].ravel()
    sf.write(path,wave,32000,subtype='PCM_16')
    yy,sr=sf.read(path,dtype='int16')
    assert sr==32000
    np.testing.assert_array_equal(yy,wave)
    thresholds=h.read(h.HERE/'additional-spans.json')['panels']
    gate=all(panels[k]['anchored']<panels[k]['current'] for k in ['historical','1050-1100','1350-1396','duet_stock_received','solo_stock_received'])
    result=dict(seal=h.digest(HERE/'forecasts.json'),scorer=h.digest(Path(__file__)),panels=panels,peer=peer,
        signed_music_audition=h.digest(path),music_quality_gate=gate,
        thresholds=dict(historical=3.516,short1=thresholds['1050-1100']['threshold_25_db'],
          short2=thresholds['1350-1396']['threshold_25_db'],
          duet=old['duet']['intact_stock']['threshold_25_percent'],
          solo_received=old['solo-primary-received']['intact_stock']['threshold_25_percent']))
    h.write(HERE/'results.json',result)
    print(panels,peer,flush=True)


if __name__=='__main__':
    main()
