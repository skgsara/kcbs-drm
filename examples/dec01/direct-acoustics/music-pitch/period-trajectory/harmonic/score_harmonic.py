"""Compare the frozen pitch-informed mixture with the same coarse estimate and wrong pitch times."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from render import HERE, WORK, ROOT, digest, fit, write_json
sys.path.insert(0,str(HERE.parent/'performance'))
from compare_cd import read_mono
import measure as previous
from predict import periods, raw
from score import chroma


def read_stock():
    control=fit.load(fit.MONTAGE/'reference.json','e1047fd0f94733ae28711f88825ca1b640204f9818c3b1a867a66d5e00d68f8f')
    a=np.load(fit.prior.verified(fit.MONTAGE/control['stock_file'],control['stock_sha256'])).reshape(4680,640)
    tx=fit.load(fit.FRESH/'transmitter.json',fit.FRESH_PIN)
    stream=fit.prior.verified(fit.FRESH/'programme.192',tx['stream_sha256'])
    with TemporaryDirectory() as d:
        path=Path(d)/'fresh.pcm'
        exe=fit.prior.verified(ROOT/'work/evs_gcc_independent/EVS_dec','e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
        subprocess.run([exe,'-q','32',stream,path],check=True,capture_output=True)
        b=np.fromfile(path,'<i2').reshape(4000,640)
    reg=fit.load(fit.HERE.parents[1]/'music-donor-spectrum/calibration/results.json','0dad69413741d1ca04b9d82ad5f957719d9aacf9012981b3a8de4a9f1f61eef8')
    if raw(a)!=control['stock_pcm_sha256'] or raw(b)!=reg['fresh_stock_sha256']:
        raise ValueError('incomplete held-out stock')
    return a,b


def run(forecast,out):
    seal=json.loads((forecast/'forecast.json').read_bytes())
    all_audio={}
    for name,r in seal['sources'].items():
        with np.load(fit.prior.verified(forecast/(name+'.npz'),r['file_sha256'])) as z:
            all_audio[name]={k:z[k] for k in z.files}
    a,b=read_stock()
    groups={}
    for name,stock,cuts in [('mixed-a',a,previous.MIXED_CUTS),('fresh-a',b,previous.FRESH_CUTS)]:
        for title,(lo,hi) in cuts.items():
            groups[title]={'reference':stock[lo:hi].ravel(),**{k:v[lo*640:hi*640] for k,v in all_audio[name].items()}}
    groups['radio']=all_audio['3205'].copy()
    prev=json.loads((WORK/'performance/results.json').read_bytes())
    cd,_=read_mono(WORK/'performance/track01.flac')
    start=2*(prev['registration_clock']['cd_minus_radio_samples']+83200)
    cd=cd[start:start+384000]
    results={}
    with TemporaryDirectory() as scratch:
        folder=Path(scratch)
        for name,items in groups.items():
            np.savez(folder/(name+'.npz'),**items)
        tool=fit.HERE.parents[1]/'on-air-music-quality'
        # Run the unmodified A1 metric and historical decoder in their own import environment.
        code="""
import json,sys
from pathlib import Path
import numpy as np
from evaluate import lsd,reference
coords,_,pcm,_,_,meta=reference()
out={}
for path in sorted(Path(sys.argv[1]).glob('*.npz')):
    with np.load(path) as z:
        ref=pcm.reshape(-1,640)[260:860] if path.stem=='radio' else z['reference'].reshape(-1,640)
        out[path.stem]={k:lsd(z[k].reshape(-1,640),ref) for k in z.files if k!='reference'}
print(json.dumps(out))
"""
        r=subprocess.run([sys.executable,'-B','-c',code,folder],cwd=tool,capture_output=True,text=True,check=True)
        distances=json.loads(r.stdout)
    for name,items in groups.items():
        target=cd if name=='radio' else items['reference']
        pitch,p,rms=periods(target,32000)
        mask=(p>=.55)&(rms>rms.max()*10**(-50/20))
        target_chroma=chroma.chroma(target)
        arms={}
        for key in ('ordered','shifted','coarse'):
            wave=items[key]
            observed=periods(wave,32000)[0]
            error=1200*abs(np.log2(observed[mask]/pitch[mask]))
            m=chroma.compare(target_chroma,chroma.chroma(wave))
            ref_rms=np.sqrt(np.mean(target.astype(float)**2))
            arms[key]=dict(chroma=m,period_within_semitone=float(np.mean(error<=100)),
                           period_median_absolute_cents=float(np.median(error)),log_spectral_distance_db=distances[name][key][0],
                           active_frames=distances[name][key][1],rms_gain_db=float(20*np.log10(np.sqrt(np.mean(wave.astype(float)**2))/ref_rms)),
                           clipped_fraction=float(np.mean((wave==-32768)|(wave==32767))))
        results[name]=arms
    if abs(results['radio']['coarse']['log_spectral_distance_db']-9.62377)>.0001:
        raise ValueError('did not reproduce the original spectral benchmark')
    controls=[v for n,v in results.items() if n!='radio']
    diff=[v['ordered']['log_spectral_distance_db']-v['coarse']['log_spectral_distance_db'] for v in controls]
    rf=results['radio']
    c=rf['ordered']['chroma']
    criteria=dict(median_heldout_lsd_difference_db=float(np.median(diff)),
                  passes_lsd=bool(rf['ordered']['log_spectral_distance_db']<rf['coarse']['log_spectral_distance_db'] and np.median(diff)<0),
                  passes_pitch=bool(c['passes_pitch_class_test'] and c['chroma_change']['aligned']>rf['shifted']['chroma']['chroma_change']['aligned']
                                    and sum(x['ordered']['chroma']['passes_pitch_class_test'] for x in controls)>=2))
    example=out.parent/'3205-period-and-envelope.wav'
    wavfile.write(example,32000,all_audio['3205']['ordered'])
    write_json(out,dict(protocol_sha256=digest(HERE/'protocol.md'),forecast_sha256=digest(forecast/'forecast.json'),
                        scorer_sha256=digest(Path(__file__)),signed_example_sha256=digest(example),scores=results,criteria=criteria))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('forecast',type=Path);p.add_argument('new_output',type=Path)
    a=p.parse_args();run(a.forecast,a.new_output)
