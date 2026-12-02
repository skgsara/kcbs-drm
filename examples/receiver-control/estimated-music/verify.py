"""Check raw-IQ reception, native gap silence, full RF forecast samples and offline music quality."""
import argparse
import json
from pathlib import Path
import sys
import wave

import numpy as np

from replay import CASES, DEST, HERE, MUSIC, ROOT, WORK, digest, flags, read, registry

HOP=640
DIRECT=np.arange(33)%3 != 1
MODEL='5f19ee30099d7d9cc9637ed2feb30702b7b96d7d8beeb18b624e2d5c1eb8c01c'
FIXED=np.arange(2631293400,2631294000,dtype=np.int64)
QUALITY_SHA='b8d067c440f651abbe1ccc1c04377b1c7e6c46509fd6fa4708f51fc6f83f61ad'
ESTIMATOR_SHA='5efc31ef2b1b7d91174c4504c583d13ea8869281355e773ff6b17fd8c9471685'


def pcm_hash(x):
    from hashlib import sha256
    return sha256(np.ascontiguousarray(x,dtype='<i2').tobytes()).hexdigest()


def received(path):
    with np.load(path,allow_pickle=False) as z:
        ticks,mask=z['ticks'],z['direct_octet_mask']
    if (mask.dtype!=bool or mask.shape!=(len(ticks),20,33) or np.any(mask[:,:,~DIRECT])
            or np.any(np.diff(ticks.astype(np.int64))<=0)):
        raise ValueError('invalid native direct projection')
    rows,slots=np.where(mask[:,:,DIRECT].all(axis=2))
    return ticks[rows].astype(np.int64)*20+slots


def samples(folder,manifest,coords):
    supported=[]
    files=[]
    full_offset=0
    for row in manifest['files']:
        path=folder/row['file']
        first=row['first_native_tick']*20+row['first_slot']
        timeline=row['timeline_slots']
        with wave.open(str(path),'rb') as f:
            if (f.getframerate(),f.getsampwidth(),f.getnchannels(),f.getnframes())!=(32000,2,1,timeline*HOP):
                raise ValueError('incorrect WAV format, duration or native frame size')
            pcm=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,HOP)
        positions=np.isin(np.arange(timeline,dtype=np.int64)+first,coords)
        offsets=np.flatnonzero(positions)
        native=offsets+first
        np.testing.assert_array_equal(native,coords[full_offset:full_offset+len(native)])
        full_offset+=len(native)
        edges=np.flatnonzero(np.diff(np.r_[False,positions,False]))
        ranges=[[int(a),int(b-a)] for a,b in edges.reshape(-1,2)]
        silence=int((~positions).sum())*HOP
        nrail=int(np.count_nonzero((pcm==-32768)|(pcm==32767)))
        if (ranges!=row['received_ranges'] or int(row['silence_samples'])!=silence or pcm[~positions].any()
                or nrail!=row['pcm_rail_samples'] or row['sha256']!=digest(path)):
            raise ValueError('music WAV coverage, gap silence, rail count or hash changed')
        supported.append(pcm[positions])
        files.append(dict(file=row['file'],sha256=digest(path),first_coordinate=first,
              last_coordinate=first+timeline-1,output_samples=pcm.size,supported_slots=len(native),
              native_runs=len(ranges),silence_samples=silence,pcm_rail_samples=nrail))
    nsil=sum(x['silence_samples'] for x in files)
    nrail=sum(x['pcm_rail_samples'] for x in files)
    if (full_offset!=len(coords) or manifest['received_slots']!=len(coords)
            or manifest['estimated_samples']!=len(coords)*HOP or manifest['silence_samples']!=nsil
            or manifest['pcm_rail_samples']!=nrail):
        raise ValueError('incomplete native timeline coverage')
    return np.concatenate(supported),files,nsil,nrail


def validate(case,directory):
    old,iq_sha,projection_sha=registry(case)
    prior=read(old/'report.json')
    out=directory/case
    report=read(out/'report.json')
    profile=report.get('diversity',report)
    native=profile['direct_slots']['file']
    projection=out/native
    source=Path(report['source'])
    if (digest(source)!=iq_sha or report['sample_pairs']!=report['consumed_sample_pairs']
            or any(report[k]!=prior[k] for k in ('sample_pairs','sample_rate_hz','status','audio'))
            or report['source_bytes']!=source.stat().st_size or report['channel_offset_hz']!=0.
            or report['source_format']!=('CS8' if case=='nov19' else 'WAV')
            or digest(projection)!=projection_sha or digest(old/native)!=projection_sha
            or report['audio']['supplied_words']!=0 or report['audio']['pcm_samples']!=0
            or digest(out/'rf/msc.bin')!=digest(old/'rf/msc.bin')
            or digest(out/'rf/signalling.bits')!=digest(old/'rf/signalling.bits')):
        raise ValueError('input, transport, native reception or verified word total changed on '+case)
    if ('diversity' in report)!=('--reacquire' in flags(case)):
        raise ValueError('wrong acquisition mode on '+case)
    estimated=report['estimated_music']
    manifest=read(out/estimated['report_file'])
    if (manifest['model_sha256']!=MODEL or estimated['model_sha256']!=MODEL
            or manifest['projection_sha256']!=projection_sha or estimated['status']!='estimated'):
        raise ValueError('music estimator model, status or native projection mismatch')
    coords=received(projection)
    pcm,files,silence,nrail=samples(out/'estimated-music',manifest,coords)
    if (estimated['estimated_samples']!=len(coords)*HOP or estimated['silence_samples']!=silence
            or estimated['files']!=['estimated-music/'+x['file'] for x in files]):
        raise ValueError('top-level listening report differs')
    seconds=report['sample_pairs']/report['sample_rate_hz']
    row=dict(source=source.name,source_sha256=iq_sha,input_rate_hz=report['sample_rate_hz'],
             iq_sample_pairs_consumed=report['consumed_sample_pairs'],iq_duration_seconds=seconds,
             command_flags=flags(case),model_sha256=MODEL,source_unchanged=True,
             native_projection_sha256=projection_sha,native_msc_sha256=digest(out/'rf/msc.bin'),
             native_signalling_sha256=digest(out/'rf/signalling.bits'),complete_transport_groups=profile['unique_complete_counters'],
             verified_evs_words=report['audio']['supplied_words'],verified_pcm_samples=report['audio']['pcm_samples'],
             acoustic_estimated_words=len(coords),acoustic_estimated_samples=len(coords)*HOP,
             acoustic_estimated_seconds=len(coords)*.02,estimated_fraction_of_input_duration=len(coords)*.02/seconds,
             explicit_gap_silence_samples=silence,explicit_gap_silence_seconds=silence/32000,
             omitted_internal_gap_words=int(coords[-1]-coords[0]+1-len(coords)-silence//HOP),
             supported_pcm_sha256=pcm_hash(pcm),pcm_rail_samples=nrail,music_files=files)
    if case=='nov28-both':
        previous=read(HERE.parent/'estimated-speech/waveform-replays.json')['nov28']
        info=report['estimated_speech']
        speech=[digest(out/name) for name in info['files']]
        if speech!=[f['sha256'] for f in previous['files']]:
            raise ValueError('simultaneous music option changed waveform-trained speech')
        row['concurrent_speech_wav_sha256']=speech
    elif 'estimated_speech' in report or (out/'estimated-speech').exists():
        raise ValueError('music-only option produced an additional speech waveform')
    fixed=None
    if case.startswith('nov27-'):
        channel=case.split('-')[1]
        score=read(MUSIC/'result.json')['receivers'][channel]['arms']['coarse']
        pin=read(MUSIC/'estimator-manifest.json')['sources'][channel]
        archive=WORK/'music-error-budget/estimator'/pin['file']
        if digest(archive)!=pin['sha256']:
            raise ValueError('unregistered donor-only RF forecast')
        with np.load(archive,allow_pickle=False) as z:
            np.testing.assert_array_equal(coords,z['coordinates'])
            np.testing.assert_array_equal(pcm,z['coarse'])
        sel=np.searchsorted(coords,FIXED)
        np.testing.assert_array_equal(coords[sel],FIXED)
        fixed=pcm[sel]
        checksum=pcm_hash(fixed)
        if checksum!=pin['signed_scored_pcm_sha256']['coarse'] or checksum!=score['in_memory_waveform_sha256']:
            raise ValueError('fixed passage differs from offline estimator')
        row['research_match']=dict(forecast_archive_sha256=pin['sha256'],all_received_samples_exact=pcm.size,
                    all_received_pcm_sha256=pcm_hash(pcm),fixed_native_coordinates=[int(FIXED[0]),int(FIXED[-1])],
                    fixed_frames=len(fixed),fixed_pcm_s16le_sha256=checksum)
    return row,fixed


def score_reference(frozen,rows):
    # The reference is a separate offline process step after both complete shipped outputs matched.
    if set(frozen)!={'nov27-3205','nov27-6140'} or not np.array_equal(*frozen.values()):
        raise ValueError('the two separate IQs did not reproduce the same 12 s forecast')
    sys.path.insert(0,str(ROOT/'examples/dec01/direct-acoustics/music-waveform-training'))
    import score_music as registered
    ids,_,pcm,_,_,info=registered.history.reference()
    pins=read(MUSIC/'result.json')
    if info!=pins['historical_reference']:
        raise ValueError('historical comparison provenance changed')
    fixed=slice(registered.history.START,registered.history.STOP)
    np.testing.assert_array_equal(ids[fixed],FIXED)
    ref=pcm.reshape(-1,HOP)[fixed]
    for case,est in frozen.items():
        channel=case.split('-')[1]
        row=pins['receivers'][channel]
        lsd,n=registered.history.lsd(est,ref)
        target=row['stock_lsd_low_erasure_curve_db'][4]
        if lsd!=row['arms']['coarse']['low_band_lsd_db'] or n!=row['arms']['coarse']['active_frames']:
            raise ValueError('historical score did not reproduce')
        rows[case]['research_match'].update(offline_lsd_50_to_8000_hz_db=lsd,active_frames=n,
             stock_25pct_erasure_lsd_db=target,stock_75pct_erasure_lsd_db=row['stock_lsd_low_erasure_curve_db'][-1],
             meets_25pct=lsd<=target)
    return dict(fixed_reference_pcm_s16le_sha256=pcm_hash(ref),historical_evidence=info['fixed_reference_evidence'],
                historical_full_decoder_pcm_sha256=info['decoded_32khz_pcm_sha256'],reference_seen_after_both_waveforms_frozen=True)


def verify(root, cases, output):
    if digest(MUSIC/'result.json')!=QUALITY_SHA or digest(MUSIC/'estimator-manifest.json')!=ESTIMATOR_SHA:
        raise ValueError('older music quality or estimator registration differs')
    rows,frozen={},{}
    for case in cases:
        rows[case],pcm=validate(case,root)
        if pcm is not None:
            frozen[case]=pcm
    off=score_reference(frozen,rows)
    if 'nov28-both' in rows:
        base,both=rows['nov28'],rows['nov28-both']
        if base['music_files']!=both['music_files'] or base['native_projection_sha256']!=both['native_projection_sha256']:
            raise ValueError('music output differs when speech is also requested')
    report=dict(model_sha256=MODEL,receiver_sha256=digest(ROOT/'scripts/receive_drm_iq.py'),
                model_loader_sha256=digest(ROOT/'scripts/kcbs_music_waveform.py'),renderer_sha256=digest(ROOT/'scripts/estimate_kcbs_music.py'),
                checker_sha256=digest(Path(__file__)),reference_comparison=off,replays=rows)
    with output.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--root',type=Path,default=DEST)
    p.add_argument('--nov27-only',action='store_true')
    args=p.parse_args()
    verify(args.root,CASES[:2] if args.nov27_only else CASES,args.output)
