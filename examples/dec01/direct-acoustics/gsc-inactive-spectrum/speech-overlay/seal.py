"""Freeze forecast audio on all registered source and radio grids before independent scoring."""
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import inactive as h
from estimate_kcbs_speech import observed
sys.path.insert(0,str(h.PRIOR))
from forecast import get_words

PREVIOUS='e7802abf46de68bda57dfd3a181efb356b3da4b6c5d5c289df7211e477a6c957'


def radio_registration():
    folder=h.ROOT/'work/dec02-spectrum/programme-listening/expanded/cf32'
    report=h.get(folder/'report.json')
    fields=h.get(h.HERE.parent/'sealed.json')['sources']['nov28-cf32']
    assert report['iq_sha256']==fields['source_sha256']
    row,=report['speech']['files']
    assert row['received_ranges']==[[0,14840]]
    radio=h.get(h.check(folder/report['receiver_report'],report['receiver_report_sha256']))
    p=folder/'radio'/radio['direct_slots']['file']
    x=h.entry(p)
    assert x['sha256']==fields['projection_sha256']
    base=h.entry(folder/row['file'])
    assert base['sha256']==row['sha256']=='43adb26e8f772e5fa78a66c8d050a097be3bde2dce1298e2aebf9a0e8de04bf9'
    return {'projection':x,'source':base,'origin':fields['native_origin'],'iq_sha256':report['iq_sha256']}


def run():
    h.registration()
    fit=h.get(h.HERE/'fit.json')
    assert fit['code']['inactive.py']==h.digest(h.HERE/'inactive.py') and fit['protocol_sha256']==h.PROTOCOL
    previous=h.get(h.check(h.PRIOR/'sealed.json',PREVIOUS))
    regs={n:{'projection':r['projection'],'source':r['files']['source'],'stock':r['stock']}
          for n,r in previous['sources'].items()}
    regs['nov28']=radio_registration()
    out={}
    for name,row in regs.items():
        coords,w=get_words(h.pinned(row['projection']))
        sr,base=wavfile.read(h.pinned(row['source']))
        assert sr==32000 and base.dtype==np.int16 and len(w)==len(base)//640
        bins,sign,arms=h.render(w,base,fit)
        if name=='nov28':
            assert int(coords[0])==row['origin']
            parent=h.get(h.HERE.parent/'sealed.json')['sources']['nov28-cf32']
            field=h.WORK.parent/'nov28-cf32.npz'
            with np.load(h.check(field,parent['output_sha256'])) as z:
                eligible=(z['pulse']!=0)&np.isin(z['group'],[7,8])
                np.testing.assert_array_equal(coords[sign!=0],z['native'][eligible])
                np.testing.assert_array_equal(bins[sign!=0],z['physical_bin'][eligible])
                np.testing.assert_array_equal(sign[sign!=0],z['pulse'][eligible])
        folder=h.WORK/'forecast'/name
        folder.mkdir(parents=True,exist_ok=True)
        fields=folder/'fields.npz'
        np.savez_compressed(fields,bins=bins,sign=sign)
        files={'source':dict(row['source'],samples=len(base),clipped=0)}
        for arm,(y,clipped) in arms.items():
            np.testing.assert_array_equal(base.reshape(-1,640)[sign==0],y.reshape(-1,640)[sign==0])
            if np.array_equal(base,y):
                path=h.ROOT/row['source']['path']
            else:
                path=folder/(arm+'.wav')
                wavfile.write(path,sr,y)
            files[arm]=dict(h.entry(path),samples=len(base),clipped=clipped)
        out[name]=dict(row,first_native_word=int(coords[0]),files=files,fields=h.entry(fields))
        print(name,int(np.count_nonzero(sign)),flush=True)
    receipt=dict(protocol_sha256=h.PROTOCOL,fit_sha256=h.digest(h.HERE/'fit.json'),parent_native_sha256=h.PARENT_SEAL,
                 previous_registry_sha256=PREVIOUS,forecast_sha256=h.digest(h.HERE/'seal.py'),sources=out)
    h.save(h.WORK/'sealed.json',receipt);h.save(h.HERE/'sealed.json',receipt)


if __name__=='__main__':
    with threadpool_limits(1):
        run()
