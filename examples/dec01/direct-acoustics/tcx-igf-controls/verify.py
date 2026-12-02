"""Compare direct-only syntax with instrumented public stock code and export sparse RF controls."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

import numpy as np

from fields import DIRECT, domain, exact, possibilities, previous_core
from export import extract
from observe import HERE, ROOT, STOCK, WORK, build, digest

FIELD = ROOT / 'work/dec02-spectrum'
AC = HERE.parent
PROTO = '4bd9f6f941c02d62618989073c9886d24126324f70ab719f91d789ab0a2aaa62'
DECODER = 'e07384175dad995379fb738a79e949cd2d25b002f65ad0fa6bda6b8f7a1f0184'
START = 2631293400
PINS = {'3205':'14278c29def1ddaaf3a56a9e9b3ba6c6751873c444c4f3cc88aa11880ef3ff06',
        '6140':'8b4cd5ad3caa7ca69fe1240158d1d437df0ab35d3fa78e7a1312deaede12346c',
        'nov28':'a137bf937225c6ccb82d09fa8f7afd2426a6f0cb779ac54a14726b861e30e22e'}


def read(path):
    return json.loads(path.read_bytes())


def check(path, pin):
    if digest(path) != pin:
        raise ValueError(f'Changed input at {path}')
    return path


def sources():
    rows = {}
    for key, ref in read(AC/'transition-tbe/stock.json')['sources'].items():
        base = FIELD/'speaker-diversity/holdouts'/key
        stream = base/'speech.192'
        projection = base/'projected.npz'
        if key == 'kss':
            base = FIELD/'kss-readback-labelled'
            stream, projection = base/'speech.192', base/'programme-slots.npz'
        elif key == 'fleurs':
            base = FIELD/'korean-readback/bandwidth-control'
            stream, projection = base/'forced/speech.192', base/'a/programme-slots.npz'
        rows[key] = (check(stream,ref['full_stock_stream_sha256']), ref['stock_pcm_s16le_sha256'],
                     check(projection,ref['native_projection_sha256']), None)
    donors = read(FIELD/'music-donor-spectrum/donors/manifest.json')['sources']
    for name in ('librosa-brahms','librosa-fishin','librosa-vibeace'):
        row = donors[name]
        rows[name] = (ROOT/'work/dec01-iq/observed-acoustics/gsc'/(name+'.192'),row['stock_pcm_sha256'],None,row['words_sha256'])
    synthetic = read(AC/'tcx-observed/result.json')['stock']
    rows['synthetic'] = (check(ROOT/'work/dec01-iq/tcx-observed/authored.192',synthetic['stream_sha256']),
                         synthetic['pcm_sha256'],None,None)
    return rows


def native(path):
    with np.load(path,allow_pickle=False) as z:
        if 'words' in z:
            words, coords, mask = z['words'], z['coords'], z['observed']
            if not np.array_equal(mask,np.broadcast_to(DIRECT,words.shape)):
                raise ValueError('Unexpected direct receipt')
            return coords, words
        bits = z['direct_octet_mask']
        if bits[:,:,~DIRECT].any():
            raise ValueError('Untransmitted octet marked observed')
        r,slot = np.nonzero(bits[:,:,DIRECT].all(axis=2))
        return z['ticks'][r].astype(np.int64)*20+slot,np.where(DIRECT,z['direct_octets'][r,slot],0)


def stock_case(item):
    name,(stream,pcm_pin,projection,word_hash) = item
    out = WORK/name
    out.mkdir(exist_ok=True)
    for label, binary in [('stock',ROOT/'work/evs_gcc_independent/EVS_dec'),('trace',WORK/'build/EVS_dec_trace')]:
        with (out/(label+'.log')).open('wb') as log:
            subprocess.run([binary,'-q','32',stream,out/(label+'.pcm')],stdout=log,stderr=log,check=True)
        check(out/(label+'.pcm'),pcm_pin)
    serial = np.fromfile(stream,'<u2').reshape(-1,266)
    assert np.all(serial[:,:2]==[0x6b21,264])
    words = np.zeros((len(serial),33),np.uint8)
    bits = serial[:,2:][:,np.repeat(DIRECT,8)]
    assert np.isin(bits,[0x7f,0x81]).all()
    words[:,DIRECT] = np.packbits(bits==0x81,axis=1)
    if word_hash:
        assert sha256(words.tobytes()).hexdigest()==word_hash
    if projection:
        coords, projected = native(projection)
        assert np.all(np.diff(coords)==1)
        np.testing.assert_array_equal(projected,words)
    eligible = set(np.flatnonzero(words[:,0]>=0xfc))
    logs = re.findall(rb'GAPCTRL ((?:[\d-]+ ){10}[\d-]+)',(out/'trace.log').read_bytes())
    assert len(logs)==len(eligible)
    profiles,states,widths,conditional = Counter(),Counter(),Counter(),Counter()
    domain_counts = Counter()
    for raw in logs:
        i,gain,ltp,prefix,core,ctx,igf_pos,zero,use_ctx,tns,shaped = map(int,raw.split())
        assert i in eligible
        eligible.remove(i)
        profiles[(gain,ltp,core)] += 1
        assert gain in (41,42) and prefix == gain+11+11*ltp and (use_ctx,tns,shaped)==(1,0,0)
        assert (prefix,igf_pos,ctx,zero) in set(possibilities(words[i],DIRECT))
        assert (prefix,igf_pos,ctx,zero) in set(possibilities(words[i],DIRECT,core))
        prev = previous_core(int(words[i-1,0])) if i else None
        if prev is not None:
            conditional[(prev,core)] += 1
            assert (prefix,igf_pos,ctx,zero) in set(possibilities(words[i],DIRECT,prev))
        dom=domain(words[i],DIRECT)
        domain_counts[dom]+=1
        assert dom & (1<<(2*ctx+zero))
        states[(ctx,zero)] += 1
        if ctx:
            widths[igf_pos-prefix-1] += 1
    assert not eligible
    assert all(a==b for a,b in conditional)
    return name,dict(words=len(words),tcx=len(logs),stream_sha256=digest(stream),stock_pcm_sha256=pcm_pin,
                     trace_pcm_sha256=digest(out/'trace.pcm'),projection_sha256=digest(projection) if projection else None,
                     visible_words_sha256=sha256(words.tobytes()).hexdigest(),joint_domains=dict(domain_counts),
                     actual_pairs={f'{a},{b}':v for (a,b),v in states.items()},
                     observed_layout_ltp_previous={f'{a},{b},{c}':v for (a,b,c),v in profiles.items()},
                     verified_prior_core={str(a):v for (a,b),v in conditional.items()},index_widths=dict(widths))


def metrics(domains):
    c = [exact(int(v),'context') for v in domains]
    g = [exact(int(v),'zero') for v in domains]
    return dict(words=len(domains),context_off=c.count(0),context_on=c.count(1),context_unknown=c.count(-1),
                envelope_transmitted=g.count(0),all_zero=g.count(1),igf_unknown=g.count(-1),
                joint_reduced=int(np.count_nonzero(domains!=15)),joint_domains=dict(Counter(map(int,domains))))


def radio(path, source):
    coordinates, words = native(check(path,PINS[source]))
    assert not np.any(words[:,~DIRECT])
    record = (np.ones(len(words),bool) if source=='nov28' else (coordinates>=START)&(coordinates<START+600))
    assert int(record.sum())==(14840 if source=='nov28' else 600)
    index = np.flatnonzero(record & (words[:,0]>=0xfc))
    previous = np.array([previous_core(int(words[i-1,0])) if i and coordinates[i]==coordinates[i-1]+1 else None for i in index])
    either = np.array([domain(words[i],DIRECT) for i in index],np.uint8)
    narrowed = np.array([domain(words[i],DIRECT,p) for i,p in zip(index,previous)],np.uint8)
    np.testing.assert_array_equal(narrowed & either,narrowed)
    changed = words.copy()
    changed[:,~DIRECT]=0xff
    assert all(domain(changed[i],DIRECT)==d for i,d in zip(index,either))
    dest=WORK/(source+'.npz')
    fields=dict(native_word=coordinates[index],unconditional_joint_domain=either,
                preceding_class=np.array([-1 if v is None else v for v in previous],np.int8),
                conditioned_joint_domain=narrowed)
    for prefix,values in [('unconditional',either),('conditioned',narrowed)]:
        for f in ('context','zero'):
            fields[prefix+'_'+f]=np.array([exact(v,f) for v in values],np.int8)
    # Independent standalone exporter works with partial words and uses each individual receipt mask.
    exported = extract(path, 0 if source=='nov28' else START, None if source=='nov28' else START+600)
    for key, values in fields.items():
        np.testing.assert_array_equal(exported[key], values)
    np.savez_compressed(dest,**exported)
    classes={label:metrics(narrowed[np.array([p==v for p in previous])]) for label,v in [('acelp',0),('tcx',1),('unknown',None)]}
    return dict(projection_sha256=PINS[source],programme_words=int(record.sum()),tcx=len(index),archive_sha256=digest(dest),
                unconditional=metrics(either),with_predecessor=metrics(narrowed),prior_subsets=classes)


def main(output):
    check(HERE/'protocol.md',PROTO)
    check(ROOT/'work/evs_gcc_independent/EVS_dec',DECODER)
    if not (WORK/'build/EVS_dec_trace').is_file():
        build()
    with ThreadPoolExecutor(max_workers=3) as pool:
        corpus=dict(pool.map(stock_case,sources().items()))
    rf = {str(k):radio(FIELD/'production-repeat-rate'/folder/'transport/direct-slots.npz',str(k))
          for k,folder in [('3205','tone'),('6140','6140')]}
    rf['nov28']=radio(FIELD/'acoustic-unit-sequence/receive/native/transport/direct-slots.npz','nov28')
    result=dict(protocol_sha256=PROTO,fields_sha256=digest(HERE/'fields.py'),verifier_sha256=digest(Path(__file__)),
                exporter_sha256=digest(HERE/'export.py'),observer_sha256=digest(HERE/'observe.py'),instrumented_decoder_sha256=digest(WORK/'build/EVS_dec_trace'),
                stock_decoder_sha256=DECODER,stock=corpus,radio=rf)
    with output.open('x') as file:
        json.dump(result,file,indent=2,allow_nan=False)
        file.write('\n')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=HERE/'results.json')
    main(parser.parse_args().output)
