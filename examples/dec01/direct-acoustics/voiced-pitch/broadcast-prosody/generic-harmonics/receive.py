"""Render the experimental gain-conditioned GENERIC speech estimate from a single IQ recording."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile
from scipy.special import expit

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(HERE.parents[2]/'generic-pitch/estimate'))
from select_branch import estimate
from evs_direct_gain_bounds import joint_gain_bounds
from kcbs_harmonic_speech import digest, synthesize

MODEL='c191de0890ee63c8ebc79bba07dc8775c2da053bd8368ace80a9cb86c0acd009'


def admitted(projection):
    model=HERE/'gain-calibration.npz'
    if digest(model)!=MODEL:
        raise ValueError('Unexpected acoustic gain calibration')
    with np.load(projection,allow_pickle=False) as z:
        words=z['direct_octets'].reshape(-1,33)
        mask=z['direct_octet_mask'].reshape(-1,33)
        coords=(20*z['ticks'].astype(np.int64)[:,None]+np.arange(20)).ravel()
    if words.shape!=mask.shape or len(words)!=len(coords) or mask[:,1::3].any():
        raise ValueError('Expected a directly received KCBS slot projection')
    pair,which,_=estimate(words,mask,coords)
    final=pair[:,:,1]
    visible=np.isfinite(final)
    single=visible.sum(axis=1)==1
    double=visible.all(axis=1)&(final[:,0]!=final[:,1])
    idx=np.flatnonzero((which>=0)&(single|double))
    hz=12800/final[idx,which[idx]]
    acceptable=(hz>=65)&(hz<=400)
    idx,hz=idx[acceptable],hz[acceptable]
    g=joint_gain_bounds(words[idx],mask[idx])
    ambiguous=double[idx]
    separation=np.zeros(len(idx))
    separation[ambiguous]=np.abs(12*np.log2(final[idx[ambiguous],0]/final[idx[ambiguous],1]))
    x=np.nan_to_num(np.column_stack((g.visible_bits,g.pitch_min,g.pitch_mean,g.pitch_max,
                                     ambiguous,separation)),nan=0)
    with np.load(model,allow_pickle=False) as params:
        confidence=expit(((x-params['mean'])/params['scale'])@params['weights']+params['bias'])
        keep=confidence>=float(params['cutoff'])
    return coords[idx[keep]],hz[keep],np.where(ambiguous[keep],2,1).astype(np.uint8),confidence[keep]


def add(listening,dest):
    report=json.loads((listening/'report.json').read_bytes())
    native_path=listening/report['receiver_report']
    if digest(native_path)!=report['receiver_report_sha256']:
        raise ValueError('Native and listening receipts differ')
    native=json.loads(native_path.read_bytes())
    meta=native.get('diversity',{}).get('direct_slots') or native.get('direct_slots')
    info=dict(format='kcbs-research-generic-harmonic-speech-v1',iq_sha256=report['iq_sha256'],
              consumed_sample_pairs=report['consumed_sample_pairs'],verified_audio_words=report['verified_audio_words'],
              receiver_sha256=digest(native_path),model_sha256=MODEL,files=[])
    if not meta or not report.get('speech',{}).get('files'):
        return info
    if report['speech']['profile']!='pitch_synchronous_contextual_speech':
        raise ValueError('Expected the contextual speech profile with 4 kHz harmonics')
    projected=native_path.parent/meta['file']
    info['projection_sha256']=digest(projected)
    if info['projection_sha256']!=report['speech']['projection_sha256']:
        raise ValueError('Speech and direct native projections differ')
    coords,hz,kind,prob=admitted(projected)
    for i,item in enumerate(report['speech']['files'],start=1):
        first=20*item['first_native_tick']+item['first_slot']
        last=first+item['samples']//640
        a,b=np.searchsorted(coords,[first,last])
        rows=coords[a:b]-first
        received=np.zeros(last-first,bool)
        for offset,length in item['received_ranges']:
            received[offset:offset+length]=True
        source=listening/item['file']
        if digest(source)!=item['sha256']:
            raise ValueError('Speech waveform and signed receipt differ')
        fs,pcm=wavfile.read(source,mmap=True)
        if fs!=32000 or len(pcm)!=(last-first)*640:
            raise ValueError('Speech samples and native word times differ')
        paired=received[rows]&pcm.reshape(-1,640)[rows].any(axis=1)
        rows=rows[paired]
        selected=np.full(last-first,np.nan)
        selected[rows]=hz[a:b][paired]
        out=dest/f'additional-generic-{i:03}.wav'
        health=synthesize(source,out,selected,first,dest/f'working-{i:03}.raw')
        fields=dest/f'additional-generic-{i:03}.npz'
        np.savez_compressed(fields,native_word=first+rows,hz=selected[rows],family=kind[a:b][paired],
                            probability=prob[a:b][paired])
        info['files'].append(dict(file=out.name,sha256=digest(out),fields=fields.name,fields_sha256=digest(fields),
                    first_native_word=first,timeline_slots=last-first,received_ranges=item['received_ranges'],
                    original_harmonic_words=item['harmonic_words'],original_sha256=item['sha256'],
                    one_branch=int((kind[a:b][paired]==1).sum()),estimated_branch=int((kind[a:b][paired]==2).sum()),
                    **health))
    return info


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('output',type=Path)
    for key,value in [('sample-rate',int),('offset-hz',float),('dream',Path),('graph',Path)]:
        p.add_argument('--'+key,type=value)
    for key in ('recover-fades','reacquire','diversity'):
        p.add_argument('--'+key,action='store_true')
    args=p.parse_args()
    src=args.iq.resolve(strict=True)
    out=args.output.resolve()
    if out.exists():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as scratch:
        dest=Path(scratch)/'finished'
        dest.mkdir()
        listening=dest/'listening'
        command=[sys.executable,'-B',str(ROOT/'scripts/listen_kcbs_iq.py'),str(src),str(listening)]
        for key in ('sample_rate','offset_hz','dream','graph'):
            val=getattr(args,key)
            if val is not None:
                command.extend(['--'+key.replace('_','-'),str(val)])
        for key in ('recover_fades','reacquire','diversity'):
            if getattr(args,key):
                command.append('--'+key.replace('_','-'))
        subprocess.run(command,check=True)
        result=add(listening,dest)
        (dest/'report.json').write_text(json.dumps(result,indent=2)+'\n')
        dest.rename(out)
    for row in result['files']:
        print(out/row['file'])


if __name__=='__main__':
    main()
