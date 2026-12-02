"""Audit the donor-selected strength and score frozen real and authored music estimates."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
STUDY=ROOT/'work/dec02-spectrum/music-donor-spectrum'
WORK=STUDY/'calibration'
PROTOCOL='56dea755ea77b5519f2992af3aa00038c94c5882a27cfe3edb3f207bf8f3c2df'
ROSTER='9a9c5e675345bc1ff3e3abf91cc53a57f7c84ccac340686257cd7724484f6392'
OLD_SEAL='4fbd0911621964331c3f18b2599508ef483d2685ab58590e205d6266b12ee0e9'
GEO='0ebc646df9eb38eda9afcd9d2ed5f9a68f7620042400b8f3a410443f86368a76'
RECEIVERS=('3205','6140','fresh-a','fresh-b')
LEVEL_PROTOCOL='c9b9c8fbb4629f85e88db5fb360c7ee6df2c9b006f3adb643b8ecd54787b3ca4'
TREATMENTS=('selected','level')
ARMS=('released','previous',*TREATMENTS)
PIECES=('harpsichord','saxophone','marimba','mandolin')
VISIBLE=np.arange(33)%3!=1
sys.path.insert(0,str(HERE.parents[1]/'on-air-music-quality'))
import evaluate as historical
sys.path.insert(0,str(ROOT/'scripts'))
import kcbs_music_waveform as released


def digest(p):
    with p.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def raw(a):
    return sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def verified(p,h):
    if digest(p)!=h:
        raise ValueError(f'File differs from registered receipt: {p}')
    return p


def read(p):
    return json.loads(p.read_bytes())


def selection(work,seal):
    data=read(verified(work/'cv/selection.json',seal['selection_sha256']))
    if (data['protocol_sha256']!=PROTOCOL or data['source_roster_sha256']!=ROSTER or data['selected_strength']!=seal['selected_strength']):
        raise ValueError('Selection and sealed predictions disagree')
    sources=set(data['folds'])
    if len(sources)!=7:
        raise ValueError('Seven donor folds required')
    for name,row in data['folds'].items():
        if set(row['training_donors'])!=sources-{name}:
            raise ValueError('Donor tuning included a held-out source')
    allowed=[];means={}
    for v in (.25,.45,.65,.85,1.05,1.25,1.45):
        key=str(v)
        samples=[r['arms'][key] for r in data['folds'].values()]
        means[v]=float(np.mean([s['distance_db'] for s in samples]))
        np.testing.assert_allclose(means[v],data['mean_donor_distance_db'][key],rtol=0,atol=1e-12)
        if all(abs(r['arms'][key]['level_db'])<=12 and r['arms'][key]['clipped_fraction']<=r['arms']['0.65']['clipped_fraction']+.001 for r in data['folds'].values()):
            allowed.append(v)
    best=min((means[v] for v in allowed),default=np.inf)
    choice=min((v for v in allowed if means[v]<=best+.01),key=lambda v:(abs(v-.65),v),default=.65)
    if allowed!=data['eligible'] or bool(not allowed)!=data['guard_failure'] or choice!=data['selected_strength']:
        raise ValueError('Donor-only selection failed to reproduce')
    return data


def freeze(work):
    verified(HERE/'protocol.md',PROTOCOL);verified(HERE/'fresh-sources.json',ROSTER)
    verified(HERE/'level-protocol.md',LEVEL_PROTOCOL)
    path=work/'forecasts/seal.json';seal=read(path)
    if set(seal['sources'])!=set(RECEIVERS) or seal['protocol_sha256']!=PROTOCOL:
        raise ValueError('Incomplete combined forecast freeze')
    for r in seal['sources'].values():
        verified(work/'forecasts'/r['file'],r['sha256'])
    donors=selection(work,seal)
    level=read(verified(work/'level.json',seal['level_selection_sha256']))
    if (seal['level_protocol_sha256']!=LEVEL_PROTOCOL or level['protocol_sha256']!=LEVEL_PROTOCOL or
            level['original_selection_sha256']!=seal['selection_sha256'] or seal['code_sha256']!=digest(HERE/'predict.py')):
        raise ValueError('Level registration, original fit, or forecast implementation differs')
    eligible=[];means={}
    for shelf in (0,3,6,9):
        for gain in (-2,0,2,4,6,8):
            key=f'{shelf}/{gain}'
            rows={n:s[key] for n,s in level['folds'].items()}
            means[shelf,gain]=float(np.mean([r['distance_db'] for r in rows.values()]))
            if all(abs(r['level_db'])<=12 and r['clip_fraction']<=donors['folds'][n]['arms']['0.65']['clipped_fraction']+.001 for n,r in rows.items()):
                eligible.append((shelf,gain))
    best=min((means[k] for k in eligible),default=np.inf)
    chosen=min((k for k in eligible if means[k]<=best+.01),key=lambda k:(abs(k[0])+abs(k[1]),k),default=(0,0))
    if (chosen!=(level['shelf_db'],level['gain_db']) or chosen!=(seal['level_shelf_db'],seal['level_gain_db'])
        or list(map(list,eligible))!=level['eligible'] or level['strength']!=seal['level_strength']):
        raise ValueError('Donor shelf and gain selection failed to reproduce')
    tx=read(verified(work/'controls/transmitter.json',seal['transmitter_sha256']))
    if tx['protocol_sha256']!=PROTOCOL or tx['sources_sha256']!=ROSTER:
        raise ValueError('Fresh transmitter differs')
    old_seal=read(verified(STUDY/'forecasts/seal.json',OLD_SEAL))
    stored={};previous_sources={};fresh_words=None
    for name in RECEIVERS:
        pin=seal['sources'][name]
        with np.load(work/'forecasts'/pin['file'],allow_pickle=False) as z:
            ids=z['coordinates'];wave={a:z[a] for a in ARMS};clip={a:z[a+'_clip_count'] for a in ARMS}
        if ids.dtype!=np.int64 or not np.all(np.diff(ids)==1):
            raise ValueError('Changed native coordinates')
        for a in ARMS:
            if wave[a].dtype!=np.int16 or wave[a].shape!=(len(ids),640) or clip[a].shape!=(len(ids),) or clip[a].dtype.kind not in 'iu':
                raise ValueError('Invalid signed waveform or pre-clipping counts')
            actual=((wave[a]==32767)|(wave[a]==-32768)).sum(axis=1)
            if np.any((clip[a]<0)|(clip[a]>actual)):
                raise ValueError('Invalid clipping receipt')
        if name in ('3205','6140'):
            orig=old_seal['sources'][name]
            if any(orig[k]!=pin[k] for k in ('iq_sha256','native_sha256','words_sha256')):
                raise ValueError('Historical receiver identity mismatch')
            with np.load(verified(STUDY/'forecasts'/orig['file'],orig['sha256']),allow_pickle=False) as z:
                np.testing.assert_array_equal(ids,z['coordinates'])
                for arm,prior_arm in [('released','baseline'),('previous','candidate')]:
                    np.testing.assert_array_equal(wave[arm],z[prior_arm])
                    np.testing.assert_array_equal(clip[arm],z[prior_arm+'_clip_count'])
            previous_sources[name]=orig['sha256']
        else:
            variant=tx['variants'][name]
            if any(variant[k]!=pin[k] for k in ('iq_sha256','native_sha256','words_sha256')):
                raise ValueError('Wrong authored IQ or projected words')
            folder=work/'controls'/name
            verified(folder/'challenge.wav',pin['iq_sha256'])
            verified(folder/'native/direct-slots.npz',pin['native_sha256'])
            with np.load(verified(folder/'programme.npz',variant['projection_sha256']),allow_pickle=False) as z:
                words=z['words'];np.testing.assert_array_equal(z['coordinates'],ids)
            if raw(words)!=variant['words_sha256'] or np.any(words[:,~VISIBLE]) or words.shape!=(4000,33):
                raise ValueError('Wrong or concealed authored words')
            np.testing.assert_array_equal(ids,np.arange(90000000,90004000))
            if fresh_words is None:
                fresh_words=words
                portable=released.estimate_run(words,ids,released.load_model())
            else:
                np.testing.assert_array_equal(words,fresh_words)
            np.testing.assert_array_equal(wave['released'],portable)
        if seal['selected_strength']==.65:
            np.testing.assert_array_equal(wave['selected'],wave['previous'])
            np.testing.assert_array_equal(clip['selected'],clip['previous'])
        stored[name]=(ids,wave,clip)
    return seal,donors,tx,stored,previous_sources


def score(source,ix,ref):
    _,wave,clip=source
    reference_rms=float(np.sqrt(np.mean((ref.astype(float)/32768)**2)))
    result={}
    for a in ARMS:
        frames=wave[a][ix];loss,active=historical.lsd(frames,ref)
        rms=float(np.sqrt(np.mean((frames.astype(float)/32768)**2)))
        result[a]=dict(distance_db=loss,rms_full_scale=rms,level_vs_stock_db=float(20*np.log10(rms/reference_rms)),
            actual_clipped_samples=int(clip[a][ix].sum()),actual_clipped_fraction=float(clip[a][ix].sum()/frames.size),
            rails=int(((frames==32767)|(frames==-32768)).sum()),signed_pcm_sha256=raw(frames))
    gains={k:{f'over_{c}_db':result[c]['distance_db']-result[k]['distance_db'] for c in ('released','previous')} for k in TREATMENTS}
    return dict(frames=len(ix),active=active,stock_rms_full_scale=reference_rms,stock_pcm_sha256=raw(ref),arms=result,treatment_gains=gains,
                gain_over_released_db=result['released']['distance_db']-result['selected']['distance_db'],
                gain_over_previous_db=result['previous']['distance_db']-result['selected']['distance_db'])


def listening_file(folder, name, frames):
    path=folder/(name+'.wav')
    samples=frames.ravel()
    wavfile.write(path,32000,samples)
    rate,readback=wavfile.read(path)
    if rate!=32000 or readback.dtype!=np.int16:
        raise ValueError('Wrong listening file format')
    np.testing.assert_array_equal(samples,readback)
    return dict(filename=path.name,rate_hz=rate,wav_sha256=digest(path),signed_pcm_sha256=raw(samples))


def run(work,save_audio):
    seal,donors,tx,data,prior=freeze(work)
    # No reference samples or complete authored G.192 are opened above this line.
    old=read(HERE.parent/'results.json')
    geo=read(verified(HERE.parent/'extended/geometry.json',GEO))
    ext=read(HERE.parent/'extended/results.json')
    if ext['geometry_sha256']!=GEO:
        raise ValueError('Incorrect independently scored external intervals')
    ids,_,pcm,blocks,good,meta=historical.reference();ref=pcm.reshape(-1,640)
    if meta!=ext['full_reference'] or not np.array_equal(geo['primary'],[[1050,1100],[1350,1396]]):
        raise ValueError('Historical reference or external geometry differs')
    subsets={'original':np.arange(260,860),'later_1':np.arange(1050,1100),'later_2':np.arange(1350,1396)}
    subsets['later_pooled']=np.concatenate((subsets['later_1'],subsets['later_2']))
    calibration={n:{} for n in subsets}
    for pct in (25,75):
        draws={n:[] for n in subsets}
        for seed in range(3):
            u=np.random.default_rng([20261212,seed]).random(len(blocks));mask=good&(u<pct/100)
            damaged=b''.join(historical.LOST if d else b for d,b in zip(mask,blocks,strict=True))
            alternate=historical.stock_decode(damaged,32).reshape(ref.shape)
            for n,ix in subsets.items():
                draws[n].append(historical.lsd(alternate[ix],ref[ix])[0])
        for n in subsets:
            calibration[n][str(pct)]=dict(draws=draws[n],mean_db=float(np.mean(draws[n])))
    radio={}
    for n,ix in subsets.items():
        segments={}
        for name in ('3205','6140'):
            native,w,_=data[name];pos=np.searchsorted(native,ids[ix]);np.testing.assert_array_equal(native[pos],ids[ix]);r=score(data[name],pos,ref[ix])
            if n=='original':
                previous=old['sources'][name]
                anchors=[previous['arms'][k]['low_band_lsd_db'] for k in ('baseline','candidate')]
                known_25=old['radio_25_percent_erasure_db']
            else:
                previous=ext['pooled_primary'][name] if n=='later_pooled' else ext['primary_passages'][int(n[-1])-1]['receivers'][name]
                anchors=[previous['arms'][k]['lsd_db'] for k in ('baseline','candidate')]
                known_25=previous['additional_erasure_calibration']['25']['mean_db']
                if calibration[n]!=previous['additional_erasure_calibration']:
                    raise ValueError('Fixed-history erasure calibration differs')
            if r['arms']['released']['distance_db']!=anchors[0] or r['arms']['previous']['distance_db']!=anchors[1] or calibration[n]['25']['mean_db']!=known_25:
                raise ValueError('Registered control failed to reproduce')
            r['reaches_local_25_percent']={k:r['arms'][k]['distance_db']<=known_25 for k in TREATMENTS}
            segments[name]=r
        eq={a:segments['3205']['arms'][a]['signed_pcm_sha256']==segments['6140']['arms'][a]['signed_pcm_sha256'] for a in ARMS}
        radio[n]=dict(calibration=calibration[n],native_half_open=[[int(ids[j[0]]),int(ids[j[-1]])+1] for j in np.split(ix,np.flatnonzero(np.diff(ix)!=1)+1)],
                      both_rf_signed_matches=eq,receivers=segments)
    stock_path=verified(work/'controls/programme.192',tx['stream_sha256'])
    stock=historical.stock_decode(stock_path.read_bytes(),32).reshape(4000,640)
    authored={}
    for i,name in enumerate(PIECES):
        ids0=np.arange(i*1000,(i+1)*1000)
        results={v:score(data[v],ids0,stock[ids0]) for v in ('fresh-a','fresh-b')}
        eq={a:np.array_equal(data['fresh-a'][1][a][ids0],data['fresh-b'][1][a][ids0]) for a in ARMS}
        authored[name]=dict(source_seconds=[12,32],programme_seconds=[i*20,(i+1)*20],filler_matches=eq,receivers=results)
    fresh=[r['receivers']['fresh-a'] for r in authored.values()]
    details={}
    for treatment in TREATMENTS:
        clips_ok=all(radio[n]['receivers']['3205']['arms'][treatment]['actual_clipped_samples']<=radio[n]['receivers']['3205']['arms']['previous']['actual_clipped_samples'] for n in subsets)
        gains=[r['treatment_gains'][treatment]['over_previous_db'] for r in fresh]
        median_gain=float(np.median(gains))
        gates=dict(improves_both_later=all(radio[n]['receivers']['3205']['treatment_gains'][treatment]['over_previous_db']>0 for n in ('later_1','later_2')),
            fresh_median_gain_at_least_point_one=median_gain>=.10,fresh_improves_on_at_least_three=sum(g>0 for g in gains)>=3,
            original_gain_over_release_at_least_half=radio['original']['receivers']['3205']['treatment_gains'][treatment]['over_released_db']>=.50,
            no_extra_real_clipped_samples=clips_ok,all_fresh_clip_fraction_below_one_percent=all(r['arms'][treatment]['actual_clipped_fraction']<.01 for r in fresh),
            all_fresh_level_within_six_db=all(abs(r['arms'][treatment]['level_vs_stock_db'])<=6 for r in fresh),
            independent_outputs_equal=all(r['both_rf_signed_matches'][treatment] for r in radio.values()) and all(r['filler_matches'][treatment] for r in authored.values()))
        details[treatment]=dict(fresh_median_gain_over_previous_db=median_gain,gates=gates,passes_promotion=all(gates.values()))
    sound={}
    if save_audio:
        folder=work/'listening';folder.mkdir(exist_ok=True)
        for treatment in TREATMENTS:
            sound[treatment]={}
            for i,name in enumerate(PIECES):
                frames=data['fresh-a'][1][treatment][i*1000:(i+1)*1000]
                sound[treatment][name]=listening_file(folder,name+'-'+treatment,frames)
            for name in ('original','later_1','later_2'):
                native,waves,_=data['3205']
                positions=np.searchsorted(native,ids[subsets[name]])
                entry=listening_file(folder,'nov27-3205-'+name+'-'+treatment,waves[treatment][positions])
                if entry['signed_pcm_sha256']!=radio[name]['receivers']['3205']['arms'][treatment]['signed_pcm_sha256']:
                    raise ValueError('Radio listening file differs from the scored signed samples')
                sound[treatment][name]=entry
    return dict(protocol_sha256=PROTOCOL,scoring_code_sha256=digest(Path(__file__)),combined_seal_sha256=digest(work/'forecasts/seal.json'),
                level_protocol_sha256=LEVEL_PROTOCOL,level_selection_sha256=seal['level_selection_sha256'],
                level_strength_shelf_gain=[seal['level_strength'],seal['level_shelf_db'],seal['level_gain_db']],selected_strength=seal['selected_strength'],donor_guard_failure=donors['guard_failure'],donor_eligible=donors['eligible'],
                selection_sha256=seal['selection_sha256'],transmitter_sha256=seal['transmitter_sha256'],
                fresh_stock_sha256=raw(stock),previous_rf_signed_archives=prior,same_dedicated_fresh_released_pcm=True,
                real=radio,authored=authored,treatments=details,listening=sound)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',type=Path,default=WORK);p.add_argument('--output',type=Path,default=HERE/'results.json');p.add_argument('--save-audio',action='store_true');a=p.parse_args()
    with threadpool_limits(limits=1):
        result=run(a.work,a.save_audio)
    with a.output.open('x') as out:
        json.dump(result,out,indent=2,allow_nan=False);out.write('\n')
