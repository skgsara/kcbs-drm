"""Verify octet-mask invariance, the signed edits and their frozen native coordinates."""
import numpy as np
from scipy.io import wavfile

from envelope import HERE,OUT,WORK,apply,checked,predict,read,save,sha,source_fields
from freeze import projection


def main():
    receipts=read(HERE/'forecasts.json')
    result={}
    old=read(WORK/'mix-seal.json')
    with np.load(checked(OUT/'model.npz',receipts['model'])) as model:
        for name,record in receipts['sources'].items():
            native=projection(name)
            with np.load(native) as z:
                w,m=z['direct_octets'].reshape(-1,33),z['direct_octet_mask'].reshape(-1,33)
                coords=(20*z['ticks'].astype('i8')[:,None]+np.arange(20)).ravel()
            idx,x=source_fields(w,m,coords)
            poisoned=np.where(m,w,w^255)
            check,y=source_fields(poisoned,m,coords)
            np.testing.assert_array_equal(idx,check)
            np.testing.assert_array_equal(x,y)
            invalid=int((~m).sum())
            # Also test a previously valid neighbor with the mode octet erased.
            check_mask=m.copy()
            check_mask[np.maximum(idx[::3]-1,0),0]=False
            if len(idx):
                idx1,x1=source_fields(w,check_mask,coords)
                idx2,x2=source_fields(np.where(check_mask,w,w^255),check_mask,coords)
                np.testing.assert_array_equal(idx1,idx2)
                np.testing.assert_array_equal(x1,x2)
            first=old['files'][name]['first_word']
            rows=coords[idx]-first
            wave=wavfile.read(checked(WORK/f'{name}-selected-received.wav',record['baseline']),mmap=True)[1]
            in_range=(rows>=0)&(rows<len(wave)//640)
            x,rows=x[in_range],rows[in_range]
            take=wave.reshape(-1,640)[rows].any(axis=1)
            pred=predict(x[take],model)
            rows=rows[take]
            with np.load(checked(OUT/f'{name}-fields.npz',record['fields'])) as z:
                np.testing.assert_array_equal(rows,z['rows'])
                np.testing.assert_array_equal(pred,z['prediction'])
                np.testing.assert_array_equal(np.roll(pred,len(pred)//2,axis=0),z['rotation'])
            for a,p in [('received',pred),('rotated',np.roll(pred,len(pred)//2,axis=0))]:
                pcm,levels=apply(wave,rows,p,receipts['strength'])
                got=wavfile.read(checked(OUT/f'{name}-{a}.wav',record['arms'][a]['sha256']),mmap=True)[1]
                np.testing.assert_array_equal(got,pcm)
                keep=np.ones(len(wave)//640,bool)
                keep[rows]=False
                np.testing.assert_array_equal(got.reshape(-1,640)[keep],
                    np.rint(wave.reshape(-1,640)[keep]*levels['gain']).astype('<i2'))
            result[name]=dict(hidden_or_missing_octets_poisoned=invalid,extra_erased_neighbor_modes=len(idx[::3]),
                         verified_dry_rows=len(rows),matching_signed_samples_per_arm=len(wave),signed_arms=2)
    save(HERE/'verification.json',dict(forecasts=sha(HERE/'forecasts.json'),scored=sha(HERE/'results.json'),
         verifier=sha(HERE/'verify.py'),sources=result))


if __name__=='__main__':
    main()
