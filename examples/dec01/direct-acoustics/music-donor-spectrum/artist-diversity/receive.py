"""Receive a KCBS IQ recording and play music rendered with 119 stock music donors."""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from artist_runtime import ROOT, digest, render_received
from receive_drm_iq import receive as receive_native


def run(a):
    out=a.output.resolve()
    iq=a.iq.resolve(strict=True)
    if out.exists():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=out.parent,prefix='.artist-spectrum-') as tmp:
        stage=Path(tmp)/'reception'
        stage.mkdir()
        native=stage/'radio'
        radio=receive_native(iq,native,a.dream,ROOT/'work/evs_gcc_independent/EVS_dec',
                             diversity=a.diversity,reacquire=a.reacquire,sample_rate=a.sample_rate,offset_hz=a.offset_hz)
        info=render_received(native,stage/'music',a.bass)
        info.update(iq_sha256=digest(iq),consumed_sample_pairs=radio['consumed_sample_pairs'],
                    native_report='radio/report.json',native_report_sha256=digest(native/'report.json'),
                    music_directory='music',bass_requested=a.bass)
        (stage/'report.json').write_text(json.dumps(info,indent=2)+'\n')
        stage.rename(out)
    print(json.dumps(info,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--dream',type=Path,default=os.getenv('KCBS_DREAM'))
    p.add_argument('--sample-rate',type=int)
    p.add_argument('--offset-hz',type=float,default=0.)
    p.add_argument('--diversity',action='store_true')
    p.add_argument('--reacquire',action='store_true')
    p.add_argument('--bass',action='store_true',help='include the fixed donor-trained bass synthesis')
    run(p.parse_args())
