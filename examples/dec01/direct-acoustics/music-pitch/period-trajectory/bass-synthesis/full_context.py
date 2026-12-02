"""Score the fixed 12-second range after unconditional full-reception bass synthesis."""
import argparse
import json
from pathlib import Path
import numpy as np

import score_bass as study
from verify import wav


def score(full,forecast,result):
    report=json.loads((full/'report.json').read_bytes())
    item,=report['files']
    origin=20*item['first_native_tick']+item['first_slot']
    path=full/report['waveform_directory']/item['file']
    if study.digest(path)!=item['sha256'] or report['requested_native_start'] is not None:
        raise ValueError('Expected a complete unconditional receiver run')
    first=2631293400
    start=(first-origin)*640
    excerpt=wav(path)[start:start+600*640]
    prior=study.fit.load(study.HERE/'results.json',
                         '1df969a026a90a6f514a3c075d7e8e0be71386cacd935218a321957ceaae1bd7')
    frozen=study.load_forecasts(forecast,prior['forecast_sha256'])
    cd,_=study.read_mono(study.WORK/'performance/track01.flac')
    offset=prior['cd_excerpt_first_sample_32k']
    comparison=study.group(dict(full_run=excerpt,base=frozen['3205']['base']),
                           cd[offset:offset+384000],study.history(),cd=True)
    if comparison['arms']['base']!=prior['scores']['radio']['arms']['base']:
        raise ValueError('The reference or common gain changed')
    study.write_json(result,dict(native_first=first,native_words=600,full_run_origin=origin,
                                 full_run_wav_sha256=item['sha256'],full_run_signed_excerpt_sha256=study.raw(excerpt),
                                 comparison=comparison))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('full_receiver',type=Path)
    p.add_argument('forecasts',type=Path)
    p.add_argument('new_result',type=Path)
    a=p.parse_args()
    score(a.full_receiver,a.forecasts,a.new_result)
