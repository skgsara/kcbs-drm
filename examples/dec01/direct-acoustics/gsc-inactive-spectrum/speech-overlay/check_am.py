"""Independently reproduce the published programme clock and primary pulse-band comparisons."""
import json
from hashlib import file_digest
from pathlib import Path
import numpy as np
from pystoi import stoi
from scipy.io import wavfile
from scipy.signal import resample_poly
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
WORK=ROOT/'work/dec02-spectrum/gsc-inactive-spectrum/speech-overlay'


def digest(path):
    with path.open('rb') as src:
        return file_digest(src,'sha256').hexdigest()


def check():
    manifest=WORK/'sealed.json'
    assert digest(manifest)=='65e4f497363db8c54f51a3679d6565514eb4003ea770ad35fb8898c89bd1b137'
    all_rows=json.loads(manifest.read_bytes())['sources']
    for row in all_rows.values():
        for item in [row['fields'],*row['files'].values()]:
            assert digest(ROOT/item['path'])==item['sha256']
    actual=all_rows['nov28']
    p=ROOT/'work/dec02-spectrum/simulcast-validation/comparison/6100.wav'
    assert digest(p)=='c9215072c875deea703b21b0ea4a9072ccbb3ec09ab720e87a7fda404207049a'
    rate,samples=wavfile.read(p)
    assert rate==12000 and samples.dtype==np.int16
    up=resample_poly(samples.astype(float),16,15)
    truth=lambda n: (n*240-63120)-326*15/16
    basis=np.cos(np.pi/256*(np.arange(112,144)[:,None]+.5)*(np.arange(256)+.5)[None,:])*np.sqrt(2/256)
    with np.load(ROOT/actual['fields']['path']) as z:
        bins,sign=z['bins'],z['sign']
    study=json.loads((HERE/'results.json').read_bytes())['on_air']
    audits={}
    for a,b in [(57,76),(95,114),(6,12)]:
        first,last=a*50,b*50
        if np.count_nonzero(sign[first:last])<10:
            continue
        idx=np.flatnonzero(sign[first:last])+first
        group_col=(bins[idx]//16-7)[:,None]*16+np.arange(16)
        am_idx=(idx[:,None]*256+np.arange(256))-int(5.26*12800)-326
        controls=[up[am_idx]@basis.T,up[am_idx+64000]@basis.T]
        references=[np.take_along_axis(c,group_col,axis=1).ravel() for c in controls]
        time=truth(first)+np.arange((last-first)*640)*3/8
        target=np.interp(time,np.arange(len(samples)),samples)/32768.
        arms={}
        for arm,row in actual['files'].items():
            sr,w=wavfile.read(ROOT/row['path'])
            assert sr==32000
            base=resample_poly(w.astype(float),2,5)
            r=base[idx[:,None]*256+np.arange(256)]@basis.T
            v=np.take_along_axis(r,group_col,axis=1).ravel()
            cosines=[float((y@v)/(np.linalg.norm(v)*np.linalg.norm(y))) for y in references]
            segment=w[first*640:last*640].astype(float)/32768.
            np.random.seed(20261202);fixed=float(stoi(target,segment,32000,extended=True))
            np.random.seed(20261202);roll=float(stoi(np.roll(target,160000),segment,32000,extended=True))
            checks=study[f'{a}-{b}']
            expected=[checks['fixed'][arm]['combined']['signed_cosine'],checks['five_seconds_late'][arm]['combined']['signed_cosine'],
                      checks['waveforms'][arm]['fixed'],checks['waveforms'][arm]['shifted']]
            values=cosines+[fixed,roll]
            np.testing.assert_allclose(values,expected,rtol=0,atol=5e-12)
            arms[arm]=values
        audits[f'{a}-{b}']=arms
    receipt=dict(windows=audits,measure_order=['cosine_fixed','cosine_five_seconds_late','estoi','estoi_rolled'],
                 tolerance=5e-12,scoring_result_sha256=digest(HERE/'results.json'),audit_sha256=digest(Path(__file__)))
    (HERE/'am-audit.json').write_text(json.dumps(receipt,indent=2)+'\n')


if __name__=='__main__':
    with threadpool_limits(1):
        check()
