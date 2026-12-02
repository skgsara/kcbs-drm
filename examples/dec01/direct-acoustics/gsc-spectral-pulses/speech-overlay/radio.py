"""Replay the GSC overlay on one IQ file using only the received native timeline and fixed models."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from scipy.io import wavfile
from threadpoolctl import threadpool_limits

import overlay as h
import listen_kcbs_iq as listen
from estimate_kcbs_speech import observed

EXCERPT=(2627431800,2627431879)


def run(iq,out,dream):
    out.mkdir(parents=True,exist_ok=False)
    radio=out/'radio'
    args=[sys.executable,'-B',h.ROOT/'scripts/receive_drm_iq.py',iq,radio,'--diversity','--dream',dream]
    with (out/'reception.log').open('wb') as log:
        subprocess.run(args,stdout=log,stderr=subprocess.STDOUT,check=True)
    native=h.read(radio/'report.json')
    product=native['diversity']['direct_slots']
    projection=radio/product['file']
    return playback(iq,out,native,projection)


def playback(iq,out,native,projection):
    coords,words=observed(projection)
    stage=out/'speech'
    stage.mkdir()
    shutil.copyfile(out/'radio/report.json',stage/'report.json')
    with (out/'released.log').open('wb') as log:
        subprocess.run([sys.executable,'-B',h.ROOT/'scripts/estimate_kcbs_speech.py',projection,
                        stage/'estimated-speech','--waveform-speech'],stdout=log,stderr=subprocess.STDOUT,check=True)
    module,prepared=listen.prepare_speech(listen.GRAPH)
    source=module.playback(stage,out,prepared)
    if source['projection_sha256']!=h.digest(projection):
        raise ValueError('Mismatched contextual timeline')
    model=h.read(h.HERE/'fit.json')
    if model['protocol_sha256']!=h.PROTOCOL or model['implementation']['overlay.py']!=h.digest(h.HERE/'overlay.py'):
        raise ValueError('Mismatched research model or registration')
    coverage=np.zeros(3,dtype=int)
    files=[]
    clips={}
    for i,row in enumerate(source['files'],1):
        path=out/row['file']
        if h.digest(path)!=row['sha256']:
            raise ValueError('Baseline changed')
        rate,base=wavfile.read(path)
        result=np.zeros_like(base)
        start=row['first_native_tick']*20+row['first_slot']
        clipped=0
        for offset,length in row['received_ranges']:
            idx=np.searchsorted(coords,start+offset)
            sl=slice(idx,idx+length)
            if not np.array_equal(coords[sl],start+offset+np.arange(length)):
                raise ValueError('Native clock disagrees')
            samples=slice(offset*640,(offset+length)*640)
            p,arms=h.predict(base[samples],words[sl],model,arms=('matched',))
            new,nclip=arms['matched']
            result[samples]=new
            coverage += [p[:,:16].any(1).sum(),p[:,16:].any(1).sum(),p.any(1).sum()]
            clipped+=nclip
        dest=out/f'gsc-speech-{i:03}.wav'
        wavfile.write(dest,rate,result)
        if start<=EXCERPT[0] and start+len(base)//640>=EXCERPT[1]:
            left=np.searchsorted(coords,EXCERPT[0]);right=np.searchsorted(coords,EXCERPT[1])
            if np.array_equal(coords[left:right],np.arange(*EXCERPT)):
                snippet=slice((EXCERPT[0]-start)*640,(EXCERPT[1]-start)*640)
                for name,arr in [('contextual',base),('overlay',result)]:
                    cut=out/f'6140-{name}.wav'
                    wavfile.write(cut,rate,arr[snippet])
                    clips[name]=dict(file=cut.name,sha256=h.digest(cut))
        files.append(dict(file=dest.name,sha256=h.digest(dest),samples=len(base),clipped=clipped,
                          first_native_word=start,received_ranges=row['received_ranges'],source_file=path.name,
                          source_sha256=row['sha256']))
    summary=dict(protocol_sha256=h.PROTOCOL,fit_sha256=h.digest(h.HERE/'fit.json'),iq_sha256=h.digest(iq),
                 implementation_sha256=h.digest(Path(__file__)),source_name=iq.name,
                 projection_sha256=h.digest(projection),consumed_pairs=native['consumed_sample_pairs'],
                 crc_valid_packets_default=native['crc_valid_packets'],complete_visible_words=len(coords),
                 source_graph=source['graph_sha256'],source_equalizer=source['equalizer_sha256'],
                 all_observed_including_partial=native['diversity']['direct_gsc_spectral_innovation'],
                 included_signed_0_400=int(coverage[0]),included_signed_400_800=int(coverage[1]),
                 included_union=int(coverage[2]),files=files,fixed_excerpt_words=EXCERPT,excerpts=clips)
    h.save(out/'report.json',summary)
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--dream',type=Path,default=h.ROOT/'work/dream-clear-control/dream')
    a=p.parse_args()
    with threadpool_limits(1):
        run(a.iq.resolve(),a.output.resolve(),a.dream.resolve())
