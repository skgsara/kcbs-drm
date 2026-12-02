"""Run the frozen line test and verify each added native packet on independent 3205 IQ."""
import argparse
from pathlib import Path
import sys

import soundfile as sf

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from survey import DEST, PIN as PARENT, detect, cases, read, save, sha
from replay import filter_iq
from run import ROOT, assemble, confirmed, checked_snapshot, kcbs_identity, native_pass, new_snapshot, save_packet_projection, stats
from track_drm_pilots import pilot_offsets, derotate
from extract_iq_channel import extract

PIN='4638512a62eccf41f20315cc3a90eac5bd676627a79a310f4b77ad438a12c20d'
OUT=DEST/'transfer'
DREAM=ROOT/'work/dream-clear-control/dream'


def sources():
    recordings = {}
    for name, entry in read(HERE / 'sources.json').items():
        path = ROOT / entry['path'] if entry['location'] == 'repository' else OUT / 'inputs' / name
        recordings[path.stem] = path
    return recordings


def check_protocol():
    if sha(HERE/'protocol.md')!=PIN or sha(HERE.parent/'protocol.md')!=PARENT:
        raise ValueError('Different transfer or original survey protocol')


def prep(name,source):
    d=OUT/name
    d.mkdir(parents=True,exist_ok=True)
    source_digest = sha(source)
    if source_digest != read(HERE / 'sources.json')[source.name]['sha256']:
        raise ValueError('Input does not match its published hash')
    if (d/'survey.json').exists():
        cached = read(d/'survey.json')
        if cached['sha256'] != source_digest:
            raise ValueError('Existing survey belongs to another recording')
        return cached
    iq=source
    if source.suffix=='.cf32':
        iq=d/'raw.wav'
        extract(source,iq,0,cf32_rate=12000)
    sfinfo=sf.info(iq)
    if sfinfo.channels!=2 or sfinfo.frames<1:
        raise ValueError('Expected genuine stereo IQ')
    if abs(sfinfo.samplerate-12000)>3 and sfinfo.samplerate!=48000:
        dest=d/'channel.wav'
        extract(iq,dest,0)
        iq=dest
    hz,metrics=pilot_offsets(iq)
    info=dict(source=str(source.relative_to(ROOT)),sha256=source_digest,input_pairs=sfinfo.frames,
              input_rate=sfinfo.samplerate,pilot=metrics,subtracted_hz=hz,lines=[],windows=0)
    if hz is not None:
        center=d/'centered.wav'
        info['centering_clipped_components']=derotate(iq,center,hz)
        with sf.SoundFile(center) as f:
            def blocks():
                length=8*f.samplerate
                for _ in range(len(f)//length):
                    data=f.read(length,dtype='float64')
                    yield data[:,0]+1j*data[:,1]
            info.update(detect(blocks(),f.samplerate))
        info['centered_sha256']=sha(center)
    save(d/'survey.json',info)
    return info


def demod(wave,folder,profile,n):
    folder.mkdir(parents=True,exist_ok=True)
    prior=folder/'arm.json'
    if prior.exists():
        record=read(prior)
    else:
        _,result=native_pass(wave,folder,DREAM,profile,n)
        record=dict(profile=profile,mlc_iterations=n,services=result['services'],crc_packets=result['crc_valid_packets'],
                    native_rows=result['native_rows'],accepted=bool(kcbs_identity(result['services'])))
        if record['accepted'] and record['native_rows']:
            record['msc_sha256']=sha(confirmed(folder))
        save(prior,record)
    msc=confirmed(folder) if record['accepted'] and record['native_rows'] else None
    if msc is not None and sha(msc)!=record['msc_sha256']:
        raise ValueError('Changed native profile')
    return record,msc


def combined(directory,paths,cache):
    directory.mkdir()
    assemble(paths,directory)
    transport=directory/'transport'
    save_packet_projection(transport/'packets.npz',transport/'direct-slots.npz')
    snapshot=checked_snapshot(transport,cache)
    return snapshot,stats(transport,snapshot)


def check(name,info):
    d=OUT/name
    if (d/'result.json').exists():
        return read(d/'result.json')
    result=dict(source=info['sha256'],survey=sha(d/'survey.json'))
    if info['subtracted_hz'] is None:
        result['status']='insufficient_pilots'
    else:
        center=d/'centered.wav'
        if sha(center)!=info['centered_sha256']:
            raise ValueError('Changed centered input')
        base,first=demod(center,d/'baseline-wiener','wiener',1)
        result['baseline_profiles']=[base]
        result['status']='no_qualifying_line'
        if info['lines']:
            second,extra=demod(center,d/'baseline-linear','linear-time',2)
            result['baseline_profiles'].append(second)
            basepaths=[p for p in (first,extra) if p is not None]
            filtered=d/'filtered.wav'
            result['front_end']=filter_iq(center,filtered,info['lines'])
            result['filtered_profiles']=[]
            paths=[]
            for profile,it in [('wiener',1),('linear-time',2)]:
                record,m=demod(filtered,d/('filtered-'+profile),profile,it)
                result['filtered_profiles'].append(record)
                if m is not None:
                    paths.append(m)
            if basepaths and paths:
                cache={}
                snap,stats_=combined(d/'base-union',basepaths,cache)
                result.update(status='tested',baseline=stats_,combined=new_snapshot(d/'filter-union',basepaths+paths,snap,cache))
            else:
                result['status']='insufficient_identified_native_output'
    save(d/'result.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['survey','test','list','summary'])
    parser.add_argument('names',nargs='*')
    args=parser.parse_args()
    check_protocol()
    p=sources()
    if args.phase=='list':
        for k,v in p.items():
            print(k,v.relative_to(ROOT))
        return
    if args.phase=='summary':
        rows = {}
        for name, source in p.items():
            folder = OUT / name
            survey = prep(name, source)
            result = read(folder / 'result.json')
            if result['survey'] != sha(folder / 'survey.json'):
                raise ValueError('Survey and demodulation receipts differ')
            row = dict(survey=survey, result=result)
            if result['status'] == 'tested':
                row['verified'] = read(folder / 'verified.json')
                if bool(row['verified']['centred']['added_units']) != ('comprehensive' in row['verified']):
                    raise ValueError('Missing standard receiver comparison')
            rows[name] = row
        receipt = dict(protocol=PIN, source_manifest=sha(HERE/'sources.json'),
                       implementation=sha(HERE/'transfer.py'), verification=sha(HERE/'verify.py'),
                       parent=PARENT, detector=sha(HERE.parent/'survey.py'), filter=sha(HERE.parent/'replay.py'),
                       pilot_code=sha(ROOT/'scripts/track_drm_pilots.py'), dream=sha(DREAM),
                       synthetic=cases(), files=rows)
        save(HERE/'results.json',receipt)
        return
    for name in args.names or p:
        if args.phase=='survey':
            r=prep(name,p[name])
            print(name,r['subtracted_hz'],[x['hz'] for x in r['lines']],flush=True)
        else:
            r=check(name,read(OUT/name/'survey.json'))
            print(name,r['status'],r.get('combined',{}).get('retention',{}).get('gains'),flush=True)


if __name__=='__main__':
    main()
