"""Check the original native-clock listening file and every untouched sample against its IQ baseline."""
import shutil

import numpy as np
from scipy.io import wavfile

import overlay as h
from estimate_kcbs_speech import observed
from evs_gsc_spectral_innovation import gsc_spectral_innovation


def run():
    folder=h.WORK/'original-6140'
    result=h.read(folder/'report.json')
    previous=h.read(h.HERE.parent/'results.json')
    prior=previous['broadcast']['6140-diversity']
    assert result['iq_sha256']==prior['source_sha256']
    srcreport=h.read(folder/'radio/report.json')
    proj=folder/'radio'/srcreport['diversity']['direct_slots']['file']
    assert h.digest(proj)==prior['projection_sha256']==result['projection_sha256']
    coords,words=observed(proj)
    f=gsc_spectral_innovation(words,np.broadcast_to(h.DIRECT_COLUMNS,words.shape))
    low=coords[f['row'][f['band0_signed_mask']]]
    high=coords[f['row'][f['band1_signed_pulses'].any(1)]]
    eligible=np.union1d(low,high)
    changed=0
    zero_supplied=0
    for rec in result['files']:
        w=folder/rec['file'];b=folder/rec['source_file']
        assert h.digest(w)==rec['sha256'] and h.digest(b)==rec['source_sha256']
        sr,c=wavfile.read(w);sr2,base=wavfile.read(b)
        assert sr==sr2==32000 and c.shape==base.shape
        grid=rec['first_native_word']+np.arange(len(c)//640)
        aud=np.zeros(len(grid),bool)
        for first,length in rec['received_ranges']:
            aud[first:first+length]=True
        assert np.array_equal(grid[aud],coords[(coords>=grid[0])&(coords<=grid[-1])])
        active=np.isin(grid,eligible)
        assert np.array_equal(c.reshape(-1,640)[~active],base.reshape(-1,640)[~active])
        assert not np.any(c.reshape(-1,640)[~aud])
        changed+=int(np.count_nonzero(c!=base))
        zero_supplied+=int((~aud).sum()*640)
    first,last=result['fixed_excerpt_words']
    assert [first,last]==[previous['audition']['first'],previous['audition']['last']+1]
    clips=result['excerpts']
    ref=folder/clips['contextual']['file'];out=folder/clips['overlay']['file']
    assert h.digest(ref)==clips['contextual']['sha256'] and h.digest(out)==clips['overlay']['sha256']
    _,x=wavfile.read(ref);_,y=wavfile.read(out)
    delta=y.astype(float)-x.astype(float)
    assert len(x)==(last-first)*640==len(y)
    assert np.any(delta)
    extra=dict(previous_diversity_projection_exact=True,all_ineligible_and_gap_samples_byte_identical=True,
               samples_changed=changed,explicit_gap_silence_samples=zero_supplied,
               excerpt_words=last-first,excerpt_low=int(np.count_nonzero((low>=first)&(low<last))),
               excerpt_high=int(np.count_nonzero((high>=first)&(high<last))),
               excerpt_union=int(np.count_nonzero((eligible>=first)&(eligible<last))),
               excerpt_peak_change_pcm_units=int(abs(delta).max()),excerpt_difference_rms_pcm_units=float(np.sqrt(np.mean(delta*delta))),
               excerpt_level_change_db=float(10*np.log10(np.mean(y.astype(float)**2)/np.mean(x.astype(float)**2))),
               audit_sha256=h.digest(h.HERE/'audit_radio.py'))
    for path in [ref,out]:
        shutil.copyfile(path,h.HERE/path.name)
    h.save(h.HERE/'radio.json',dict(result,independent_delivery_audit=extra))


if __name__=='__main__':
    run()
