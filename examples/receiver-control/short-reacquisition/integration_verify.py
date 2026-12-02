"""Backcheck actual receiver CLI output against independently demodulated native data."""
from hashlib import file_digest
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

from verify import ORIGINAL, ROOT, WORK, retained, verify_directory


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()


def equal_bytes(first, second):
    if digest(first)!=digest(second):
        raise ValueError(f'{first} differs from {second}')


def schedule(frames, rate):
    starts = []
    if frames>64*rate:
        starts.append(0)
        while (starts[-1]+64)*rate<frames:
            starts.append(starts[-1]+56)
    if 20*rate<=frames<=72*rate:
        starts.extend(x for x in (1.25,3.5,6,18,30,42,54) if round(x*rate)+12*rate<=frames)
    return { (p,round(t*rate),min(frames,round(t*rate)+64*rate)) for p in ('wiener','linear-time') for t in starts }


def playback(root, field, known, pin):
    data=read(root/field/'report.json')
    if data['projection_sha256']!=pin:
        raise ValueError('Playback used another projection')
    observed=[]
    for r in data['files']:
        wav=root/field/r['file']
        if r['sha256']!=digest(wav):
            raise ValueError('Published playback WAV SHA differs')
        y,rate=sf.read(wav,dtype='int16')
        if rate!=32000 or y.ndim!=1 or len(y)!=r['timeline_slots']*640:
            raise ValueError('Unexpected playback clock')
        good=np.zeros(r['timeline_slots'],bool)
        for start,length in r['received_ranges']:
            good[start:start+length]=True
        if y.reshape(-1,640)[~good].any():
            raise ValueError('Samples in an unreceived slot')
        epoch=20*r['first_native_tick']+r['first_slot']
        observed.extend(epoch+np.flatnonzero(good))
    np.testing.assert_array_equal(observed,known)
    if data['estimated_samples']!=640*len(known):
        raise ValueError('Published estimated duration differs')
    return dict(sample_count=data['estimated_samples'], silence=data['silence_samples'], files=[r['sha256'] for r in data['files']])


def run():
    integrated=WORK/'integrated'
    commands=read(integrated/'commands.json')
    if digest(ROOT/'scripts/receive_drm_iq.py')!=commands['receiver_sha256']:
        raise ValueError('Receiver changed since integration')
    results={}
    cache={}
    for name,cmd in sorted(commands['sources'].items()):
        path=integrated/name
        report=read(path/'report.json')
        div=report['diversity']
        source=Path(report['source'])
        if digest(source)!=cmd['source_sha256'] or digest(Path(report['dream']))!=commands['dream_sha256']:
            raise ValueError('Command source or executable changed')
        n,rate=report['sample_pairs'],report['sample_rate_hz']
        if (n,rate)!=(cmd['samples'],cmd['sample_rate']):
            raise ValueError('Wrong original input clock')
        expected=schedule(n,rate) if '--reacquire' in cmd['options'] else set()
        windows=div.get('reacquisition_windows',[])
        actual={(r['profile'],*r['source_sample_range']) for r in windows}
        if (actual!=expected or len(windows)!=len(actual) or div['status']!='combined' or
            [(r['profile'],r['mlc_iterations']) for r in div['passes']]!=[('wiener',1),('linear-time',2),('linear-time-modmetric',2)]):
            raise ValueError('Integrated restart schedule differs')
        for r in windows:
            if r['mlc_iterations']!={'wiener':1,'linear-time':2}[r['profile']]:
                raise ValueError('Wrong restart MLC iteration count')
        combined=verify_directory(path/'diversity/transport',cache)
        single=verify_directory(path/'transport',cache)
        retained(single,combined)
        actual_coverage=combined[0].coverage
        attrs=('packets','units','groups','complete_direct_words')
        out=dict(samples=n,rate=rate,source_sha256=cmd['source_sha256'], starts_samples=sorted({s for _,s,_ in expected}),
                 primary={k:single[0].coverage[k] for k in attrs},combined={k:actual_coverage[k] for k in attrs},
                 old_and_study_native_wire_witnesses_verified=combined[0].wire_checks)
        if name in ORIGINAL or name.startswith('prefix-'):
            prefix=name.startswith('prefix-')
            scenario=WORK/'prefix/first'/name.removeprefix('prefix-') if prefix else WORK/'first'/name
            prior=get_paths(name,scenario,prefix)
            equal_bytes(path/'rf/msc.bin',prior/'rf/msc.bin')
            equal_bytes(path/'rf/signalling.bits',prior/'rf/signalling.bits')
            if not prefix:
                retained(verify_directory(prior/'transport',cache),single,identical=True)
            study=verify_directory(scenario/'combined/transport',cache)
            retained(study,combined,identical=True)
            delta=retained(verify_directory(scenario/'base/transport',cache),combined)
            out['study_baseline_added']={k:delta['gains'][k] for k in attrs}
            summary=read(scenario/'result.json')
            if prefix:
                key=name.removeprefix('prefix-')
                archived=ROOT/'work/dec02-spectrum'/({'3205':'3205-diversity','6140':'6140-diversity','173139':'receiver/nov19-transition'}[key])
                original=Path(read(archived/'report.json')['source'])
                if digest(original)!=summary['source_sha256'] or n!=54*rate:
                    raise ValueError('Unexpected original prefix source')
                if source.suffix=='.cs8':
                    with original.open('rb') as handle:
                        if handle.read(2*n)!=source.read_bytes():
                            raise ValueError('Raw integrated prefix samples differ')
                else:
                    block,clock=sf.read(original,dtype='int16',frames=n)
                    prefix_samples,prefix_clock=sf.read(source,dtype='int16')
                    if rate!=clock or clock!=prefix_clock:
                        raise ValueError('WAV prefix clock differs')
                    np.testing.assert_array_equal(block,prefix_samples)
                out['original_prefix_samples_equal']=True
            new_windows=summary['passes'] if prefix else summary['windows']
            for w in new_windows:
                if w['start_seconds'] is None:
                    continue
                matches=[r for r in windows if r['profile']==w['profile'] and r['source_sample_range']==w['original_sample_range']]
                if len(matches)!=1 or matches[0]['identity_accepted']!=w['fac_accepted']:
                    raise ValueError('Research and released window identity differ')
                r=matches[0]
                if w['msc_sha256'] and digest(path/r['directory']/'rf/msc.bin')!=w['msc_sha256']:
                    raise ValueError('Restart native demodulation differs')
                if w['signalling_sha256'] and digest(path/r['directory']/'rf/signalling.bits')!=w['signalling_sha256']:
                    raise ValueError('Restart FAC/SDC trace differs')
            out['study_combined_exact']=True
        else:
            control=(ROOT/'work/dec02-spectrum/receiver/3205-transition' if name=='above-72s' else
                     integrated/('below-20s-diversity' if name=='below-20s' else 'below-20s'))
            retained(verify_directory(control/'transport',cache),single,identical=True)
            retained(verify_directory(control/'diversity/transport',cache),combined,identical=True)
            prior=read(control/'report.json')['diversity']
            if [(r['profile'],r['source_sample_range']) for r in prior.get('reacquisition_windows',[])]!=[(r['profile'],r['source_sample_range']) for r in windows]:
                raise ValueError('Duration boundary changed old schedule')
            out['out_of_range_control_exact']=True
        if name in ('170052','170940'):
            if report['audio']['supplied_words'] or report['audio']['pcm_samples']:
                raise ValueError('Actual codec-supplied audio appeared unexpectedly')
            arr=combined[1]
            complete=arr['direct_octet_mask'].sum(axis=-1)==22
            known=(20*arr['ticks'][:,None]+np.arange(20))[complete]
            pin=digest(path/'diversity/transport/direct-slots.npz')
            out['estimated_audio']={field:playback(path,field,known,pin) for field in ('estimated-music','estimated-speech')}
        results[name]=out
    if set(results)!=set(ORIGINAL)|{'prefix-3205','prefix-6140','prefix-173139','above-72s','below-20s','below-20s-diversity'}:
        raise ValueError('Missing integrated CLI controls')
    from receive_drm_iq import acquisition_windows
    long={}
    for label in ('3205-transition','6140-transition','nov19-transition'):
        p=ROOT/'work/dec02-spectrum/receiver'/label/'report.json'
        info=read(p)
        frames,rate=info['sample_pairs'],info['sample_rate_hz']
        wanted=schedule(frames,rate)
        recorded={(r['profile'],*r['source_sample_range']) for r in info['diversity']['reacquisition_windows']}
        routine={(profile,round(t*rate),min(frames,round(t*rate)+64*rate))
                 for profile in ('wiener','linear-time') for t in acquisition_windows(frames,rate)}
        if recorded!=wanted or recorded!=routine:
            raise ValueError('Archived long recording schedule changed')
        long[label]=dict(samples=frames,rate=rate,profile_windows=len(recorded),report_sha256=digest(p))
    return dict(command_receipt_sha256=digest(integrated/'commands.json'),verifier_sha256=digest(Path(__file__)),sources=results,
                archived_long_schedules=long)


def get_paths(name,scenario,prefix):
    if prefix:
        return scenario/'full-wiener'
    source=ROOT/ORIGINAL[name][0]
    return source.parent.parent if name.startswith('17') else source.parent


if __name__=='__main__':
    json.dump(run(),sys.stdout,indent=2,allow_nan=False)
    print()
