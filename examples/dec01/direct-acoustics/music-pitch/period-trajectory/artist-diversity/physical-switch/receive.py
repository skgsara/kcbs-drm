"""Render the experimental TCX-switched musical estimate from one KCBS IQ recording."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import hybrid as h
from direct_kcbs_text import kcbs_identity
from estimate_kcbs_music import MusicFiles
from estimate_kcbs_speech import observed
from receive_drm_iq import receive

def run(args):
    src=args.iq.resolve(strict=True)
    out=args.output.resolve()
    if out.exists():
        raise FileExistsError(out)
    if (args.start_native is None)!=(args.words is None) or (args.words is not None and (args.words<=0 or args.start_native<0)):
        raise ValueError('Specify both a nonnegative native first word and a positive word count to render a bounded interval')
    out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=out.parent,prefix='.tcx-switch-') as folder:
        stage=Path(folder)/'delivery'
        stage.mkdir()
        radio=stage/'radio'
        info=receive(src,radio,args.dream,h.r.ROOT/'work/evs_gcc_independent/EVS_dec',
            sample_rate=args.sample_rate,offset_hz=args.offset_hz,diversity=args.diversity,reacquire=args.reacquire)
        source=info.get('diversity',{}).get('direct_slots') or info.get('direct_slots')
        report=dict(status='no_kcbs_words',source_sha256=h.r.digest(src),consumed_sample_pairs=info['consumed_sample_pairs'],
            native_report='radio/report.json',native_sha256=h.r.digest(radio/'report.json'),
            correction_weights_sha256=h.CORRECTION,period_weights_sha256=h.r.MODEL,original_broadband_weights_sha256=h.artist.ARTIST_SHA,
            original_bass_weights_sha256=h.artist.BASS_SHA,output_directory='music',received_words=0,estimated_samples=0,files=[])
        if source and kcbs_identity(info.get('services',[])):
            path=radio/source['file']
            coords,words=observed(path)
            report.update(projection_sha256=h.r.digest(path),full_complete_words=len(coords))
            if args.start_native is not None:
                keep=(coords>=args.start_native)&(coords<args.start_native+args.words)
                coords,words=coords[keep],words[keep]
                report['selected_native_half_open']=[args.start_native,args.start_native+args.words]
            playback=stage/'music'
            playback.mkdir()
            files=MusicFiles(playback,int(coords[0]) if len(coords) else 0)
            assets=h.load()
            runs=np.split(np.arange(len(coords)),np.flatnonzero(np.diff(coords)!=1)+1)
            try:
                for idx in runs:
                    if not len(idx):
                        continue
                    first,stop=int(idx[0]),int(idx[-1])+1
                    pos=first
                    for block in h.render_run(words[first:stop],coords[first:stop],assets):
                        files.append(int(coords[pos]),block)
                        pos+=len(block)
                    if pos!=stop:
                        raise ValueError('Playback changed native time')
            finally:
                files.finish()
            report.update(status='experimental_music_estimate' if len(coords) else 'no_complete_words_in_range',
                contiguous_spans=sum(bool(len(idx)) for idx in runs),received_words=len(coords),estimated_samples=len(coords)*640,
                silence_samples=sum(e['silence_samples'] for e in files.files),files=files.files)
        (stage/'report.json').write_text(json.dumps(report,indent=2)+'\n')
        stage.rename(out)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--dream',type=Path)
    p.add_argument('--sample-rate',type=int)
    p.add_argument('--offset-hz',type=float,default=0.)
    p.add_argument('--diversity',action='store_true')
    p.add_argument('--reacquire',action='store_true')
    p.add_argument('--start-native',type=int)
    p.add_argument('--words',type=int)
    print(json.dumps(run(p.parse_args()),indent=2))
