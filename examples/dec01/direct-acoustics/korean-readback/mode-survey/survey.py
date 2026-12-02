"""Classify directly carried 13.2 kb/s signalling and compare complete sources to stock EVS."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from build_trace import HERE, ROOT, SRC, WORK, digest

FIELD = ROOT/'work/dec02-spectrum'
NOV27 = ROOT/'work/dec01-iq/nov27-research'
READ = FIELD/'korean-readback'
SEOUL = FIELD/'speaker-diversity/holdouts'
HYUN_NAME = 'librivox-ko-hyun-01'
HYUN = ROOT/'work/dec01-iq/issue4-acelp/run1'/HYUN_NAME/'speech.192'
STOCK = ROOT/'work/evs_gcc_independent/EVS_dec'
BANDS = ('NB','WB','SWB','FB')
CORE_NAME = {0:'ACELP',1:'TCX20',2:'TCX10',3:'HQ'}


def read(path):
    return json.loads(path.read_bytes())


def checked(path, pin):
    if digest(path) != pin:
        raise ValueError(f'Unexpected input: {path}')
    return path


def stock_signalling_table():
    code=(SRC/'lib_com/rom_com.c').read_text()
    section=code.split('ACELP_13k20, 5,',1)[1].split('ACELP_32k, 4,',1)[0]
    tags=re.findall(r'SIG2IND\(\s*(\w+),\s*(\w+),\s*([01]),\s*([01])\)',section)
    if len(tags)!=32:
        raise ValueError('Expected all 32 entries of the 13.2 kb/s joint signalling table')
    return tags


def decode_header(value, table):
    code, band, _, rf = table[value >> 3]
    if code == 'AUDIO' and band == 'NB':
        # The 13.2k table contains this entry, but decision_matrix_dec flags it as bad.
        return 'UNKNOWN', 'REJECTED', 'UNKNOWN', False
    if rf == '1':
        core='TCX20' if value & 4 else 'ACELP'
    elif code=='LR_MDCT':
        core='TCX20' if value & 4 else 'HQ'
    else:
        core='ACELP'
    return band, core, code, rf=='1'


def counts(items):
    return dict(sorted(Counter(items).items()))


def classify(first, table):
    rows=[decode_header(int(v),table) for v in first]
    return dict(frames=len(rows),bandwidth=counts([r[0] for r in rows]),
                core=counts([r[1] for r in rows]),table_coder=counts([r[2] for r in rows]),
                joint_band_and_core=counts([r[0]+' '+r[1] for r in rows]),
                channel_aware=sum(r[3] for r in rows),
                header_hex_histogram=counts([f'{v:02x}' for v in first]))


def direct(path):
    with np.load(path,allow_pickle=False) as data:
        ticks=data['ticks']
        values=data['direct_octets'][:,:,0]
        mask=data['direct_octet_mask'][:,:,0]
        if len(ticks)!=len(np.unique(ticks)) or not np.all(np.diff(ticks)>0):
            raise ValueError('Invalid phase clock')
        if values.shape!=(len(ticks),20) or mask.dtype!=bool:
            raise ValueError('Unexpected projected first-octet schema')
        coordinates=(ticks[:,None]*20+np.arange(20))[mask]
        first=values[mask]
        between=(int(ticks[-1])-int(ticks[0])+1)*20
        return first, coordinates, dict(input_projection=str(path.relative_to(ROOT)),projection_sha256=digest(path),
            first_octets_sha256=sha256(first.tobytes()).hexdigest(),
            native_tick_first_last=[int(ticks[0]),int(ticks[-1])],
            slots_between_first_and_last_phase=between,
            unknown_first_octets_in_present_phases=int(mask.size-mask.sum()),
            slots_in_missing_phases=between-mask.size,
            unknown_header_slots_within_span=between-len(first))


def radio(table):
    roots={name:FIELD/'receiver'/folder for name,folder in (
        ('November 15 3205','3205-waveform'),('6140you','6140-waveform'),('November 19','nov19-waveform'))}
    roots['November 28 6140']=FIELD/'simulcast-validation/receiver-waveform'
    old=read(ROOT/'examples/nov27/validation/iq-projection-score.json')
    results={}
    projections={}
    for name,folder in [*roots.items(),*[(f'November 27 {f}',NOV27/('rf-'+f)) for f in ('3205','6140')]]:
        p=folder/'transport/direct-slots.npz'
        if name.startswith('November 27'):
            checked(p,old['receivers'][name.split()[-1]]['input']['sha256'])
        first,coord,info=direct(p)
        if name in roots and len(first)!=read(folder/'report.json')['direct_slots']['observed_mode_octets']:
            raise ValueError('Projection disagrees with independent receiver receipt')
        results[name]={**info,**classify(first,table)}
        if name.startswith('November 27'):
            projections[name]=(first,coord)
    (f1,c1),(f2,c2)=projections.values()
    shared,i1,i2=np.intersect1d(c1,c2,return_indices=True)
    return results,dict(shared_native_slots=len(shared),disagreeing_first_octets=int(np.sum(f1[i1]!=f2[i2])),
          union_received_slots=len(np.union1d(c1,c2)),shared_header_bytes_sha256=sha256(f1[i1].tobytes()).hexdigest())


def g192(path):
    words=np.fromfile(path,'<u2').reshape(-1,266)
    if not (words[:,:2]==[0x6b21,264]).all() or not np.isin(words[:,2:],[0x7f,0x81]).all():
        raise ValueError('Expected complete good 264-bit G.192 frames')
    return np.packbits(words[:,2:10]==0x81,axis=1).ravel()


def trace_stream(name, file, first, table, work):
    if not np.array_equal(g192(file),first):
        raise ValueError('Source and received headers disagree')
    expected=[decode_header(int(v),table) for v in first]
    with TemporaryDirectory(dir=work) as temporary:
        temp=Path(temporary)
        def decode(binary, dest):
            return subprocess.run([binary,'-q','32',file,dest],check=True,stdout=subprocess.DEVNULL,
                                  stderr=subprocess.PIPE).stderr
        log=decode(work/'EVS_dec_trace',temp/'traced.pcm')
        decode(STOCK,temp/'stock.pcm')
        pcm_hash=digest(temp/'traced.pcm')
        if pcm_hash!=digest(temp/'stock.pcm') or (temp/'traced.pcm').stat().st_size!=len(first)*1280:
            raise ValueError('Trace changed stock output or sample count')
    rows=[tuple(map(int,match)) for match in re.findall(rb'^BWTRACE (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)$',log,re.M)]
    if len(rows)!=len(expected):
        raise ValueError(f'Missing stock state at {name}')
    errors=[]
    for i,((band,core,_,rf),(bw,core_id,bfi,rf_id,mode,rate)) in enumerate(zip(expected,rows)):
        if (band,core,rf)!=(BANDS[bw],CORE_NAME[core_id],bool(rf_id)) or rate!=13200 or bfi or mode!=(2 if (rf or core=='TCX20') else 1):
            errors.append(i)
    if errors:
        raise ValueError(f'{name}: stock state mismatch on frames {errors[:20]}')
    return dict(stock_checked_frames=len(rows),stock_band_core_rf_mode_rate_or_bad_frame_disagreements=len(errors),
                clear_stream_sha256=digest(file),same_pcm_as_unmodified_stock_sha256=pcm_hash)


def run(work,forced_trace):
    checked(STOCK,'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184')
    build=read(work/'build.json')
    checked(work/'EVS_dec_trace',build['traced_binary_sha256'])
    table=stock_signalling_table()
    fields,cross=radio(table)
    pin=read(READ/'frozen.json')
    sender=read(checked(READ/'sender.json',pin['sender_sha256']))
    intervention=read(READ/'bandwidth-control/transmitter.json')
    results={}
    streams=[]
    kss=FIELD/'kss-readback'
    kss_pin=read(kss/'frozen.json')
    kss_sender=read(checked(kss/'sender.json',kss_pin['sender_sha256']))
    if forced_trace:
        seal=read(READ/'bandwidth-control/predictions.json')
        if not seal['all_four_waves_sealed_before_stock_decode'] or seal['transmitter_sha256']!=digest(READ/'bandwidth-control/transmitter.json'):
            raise ValueError('Missing forced waveform freeze')
    for label,stream,projection,proj_pin,stream_pin,cohort in [
        ('FLEURS adaptive',READ/'speech.192',READ/'programme-slots.npz',pin['projection_sha256'],sender['stream_sha256'],pin),
        ('KSS adaptive',kss/'speech.192',kss/'programme-slots.npz',kss_pin['projection_sha256'],kss_sender['stream_sha256'],kss_pin),
        ('FLEURS forced',READ/'bandwidth-control/forced/speech.192',READ/'bandwidth-control/a/programme-slots.npz',
         intervention['variants']['a']['projection_sha256'],intervention['forced']['stream_sha256'],pin)]:
        first,coordinate,info=direct(checked(projection,proj_pin))
        if len(first)!=cohort['source_words'] or not np.all(np.diff(coordinate)==1):
            raise ValueError('Incomplete readback programme')
        if label=='FLEURS forced':
            other=READ/'bandwidth-control/b/programme-slots.npz'
            other_first,other_coords,_=direct(checked(other,intervention['variants']['b']['projection_sha256']))
            np.testing.assert_array_equal(coordinate,other_coords)
            np.testing.assert_array_equal(first,other_first)
            info['second_independent_fill_projection_sha256']=digest(other)
        centers=np.arange(len(first))*640+320
        source=np.zeros(len(first),dtype=bool)
        utterances=[]
        for item in cohort['utterances']:
            keep=(centers>=item['start_sample'])&(centers<item['end_sample'])
            source|=keep
            utterances.append(dict(filename=item['filename'],source_centers=int(keep.sum()),
                              bandwidth=classify(first[keep],table)['bandwidth']))
        results[label]=dict(**info,**classify(first,table),source_frame_centers=classify(first[source],table)['bandwidth'],
            padding_and_pause_centers=classify(first[~source],table)['bandwidth'],utterances=utterances)
        if label!='FLEURS forced' or forced_trace:
            streams.append((label,checked(stream,stream_pin),first))
    hold=read(SEOUL/'manifest.json')
    for name,manifest_pin in sorted(hold['receipts'].items()):
        folder=SEOUL/name
        clip=read(checked(folder/'manifest.json',manifest_pin))
        p=checked(folder/'projected.npz',clip['files']['projected.npz'])
        with np.load(p,allow_pickle=False) as z:
            if not z['observed'][:,0].all() or not np.all(np.diff(z['coords'])==1):
                raise ValueError('Seoul receiver is missing a header')
            first=z['words'][:,0]
        results[name]=dict(**classify(first,table),projection_sha256=digest(p),recording=clip['recording'])
        streams.append((name,checked(folder/'speech.192',clip['files']['speech.192']),first))
    hyun=next(item for item in read(HERE.parent.parent/'issue4-acelp/result.json')['sources'] if item['name']==HYUN_NAME)
    first=g192(checked(HYUN,hyun['stream_sha256']))
    results[HYUN_NAME]=classify(first,table)
    streams.append((HYUN_NAME,HYUN,first))
    with ThreadPoolExecutor(max_workers=3) as pool:
        for (name,_,_),trace in zip(streams,pool.map(lambda row:trace_stream(*row,table,work),streams)):
            results[name].update(trace)
    return dict(public_stock_sources=build,stock_decoder_sha256=digest(STOCK),script_sha256=digest(Path(__file__)),
                bandwidth_table=[dict(index=i,coder=c,bandwidth=b,sharp=int(s),channel_aware=int(r)) for i,(c,b,s,r) in enumerate(table)],
                field_recordings=fields,nov27_shared_reception=cross,authored_sources=results,
                total_stock_decoded_frames=sum(len(first) for _,_,first in streams),forced_complete_stock_trace=forced_trace)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,default=WORK)
    p.add_argument('--trace-forced',action='store_true',help='Include the complete intervention stream after its estimator freeze')
    p.add_argument('result',type=Path)
    a=p.parse_args()
    a.result.write_text(json.dumps(run(a.work,a.trace_forced),indent=2,allow_nan=False)+'\n')
