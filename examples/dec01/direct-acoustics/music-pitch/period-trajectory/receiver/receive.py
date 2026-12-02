"""Demodulate one KCBS IQ recording and sonify the estimated dominant repeat rate."""
import argparse
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from threadpoolctl import threadpool_limits

import runtime as rt
from direct_kcbs_text import kcbs_identity
from estimate_kcbs_repeat_rate import MODEL, render
from estimate_kcbs_speech import digest


def word_duration(seconds):
    try: n=Decimal(seconds)*50
    except InvalidOperation as error: raise argparse.ArgumentTypeError('Expected a duration in seconds') from error
    if not n.is_finite() or n<=0 or n!=n.to_integral_value():
        raise argparse.ArgumentTypeError('Duration must be a positive multiple of 0.02 seconds')
    return int(n)


def main(a):
    iq=a.iq.resolve(strict=True);out=a.output.resolve()
    if out.exists(): raise FileExistsError(out)
    if a.start_native is not None and a.start_native<0:
        raise ValueError('The start must be nonnegative')
    # Additional fixed resources are numerical model data, not signal inputs.
    if digest(MODEL)!=(rt.HERE/'model.sha256').read_text().strip():
        raise ValueError('The packaged period model differs')
    out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=out.parent,prefix='.period-receive-') as scratch:
        stage=Path(scratch)/'delivery';stage.mkdir()
        native=stage/'radio'
        command=[sys.executable,'-B',str(rt.ROOT/'scripts/receive_drm_iq.py'),str(iq),str(native)]
        if a.dream: command.extend(['--dream',str(a.dream.resolve())])
        if a.sample_rate is not None: command.extend(['--sample-rate',str(a.sample_rate)])
        if a.offset_hz: command.extend(['--offset-hz',str(a.offset_hz)])
        if a.diversity: command.append('--diversity')
        if a.reacquire: command.append('--reacquire')
        with (stage/'demod.log').open('w') as log:
            finish=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
        if finish.returncode:
            raise RuntimeError((stage/'demod.log').read_text()[-3500:])
        native_report=json.loads((native/'report.json').read_bytes())
        projection=native_report.get('diversity',{}).get('direct_slots') or native_report.get('direct_slots')
        if projection and kcbs_identity(native_report['services']):
            model=rt.load_model(MODEL)
            summary=render(native/projection['file'],stage/'repeat-rate',model,a.start_native,a.seconds)
        else:
            summary=dict(status='no_kcbs_projection',received_words=0,files=[])
        summary.update(iq_sha256=digest(iq),consumed_sample_pairs=native_report['consumed_sample_pairs'],
                       native_report='radio/report.json',native_report_sha256=digest(native/'report.json'),
                       playback_directory='repeat-rate' if projection and kcbs_identity(native_report['services']) else None)
        (stage/'report.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
        stage.rename(out)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('iq',type=Path);p.add_argument('output',type=Path,help='new delivery directory')
    p.add_argument('--dream',type=Path,help='finite-input Dream executable')
    p.add_argument('--sample-rate',type=int,help='complex pairs per second for raw CS8/CF32')
    p.add_argument('--offset-hz',type=float,default=0.)
    p.add_argument('--diversity',action='store_true');p.add_argument('--reacquire',action='store_true')
    p.add_argument('--start-native',type=int,help='inclusive absolute 20 ms word coordinate, 20*tick + slot')
    p.add_argument('--seconds',type=word_duration,help='duration after the start, in 20 ms increments')
    with threadpool_limits(limits=1): main(p.parse_args())
