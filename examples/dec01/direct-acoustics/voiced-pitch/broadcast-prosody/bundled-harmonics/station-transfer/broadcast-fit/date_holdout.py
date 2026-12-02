"""Seal the four signed outputs on a different date before opening its independent clock or AM."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from evaluate_holdouts import (ARMS, HERE, REGISTRY, ROOT, WORK, digest, fit_receipt, freeze_one,
                               load_waves, metric, pcm, read, save)
from evaluate_holdouts import fit_model

SOURCE = WORK/'public-reference-access/digital-results/7l4iou/listen'
BASE = SOURCE/'speech-001.wav'
DIRECT = SOURCE/'radio/diversity/transport/direct-slots.npz'
BASE_SHA = '9d710ae84ae125db4ee6ce029e13948f675564279446bf731304a2a2e16cb5cc'
DIRECT_SHA = 'b2209867b2ec325419fdcc8f9cda718779b667ee8e179d1e9fa7ba1b9e662be9'
FIRST = 2641025640
DATE_KEY = 'nov29-7l4iou'
FORECAST = HERE/'fixture-date-forecasts.json'
RESULT = HERE/'fixture-date-results.json'


def freeze(weights,folder):
    if digest(BASE)!=BASE_SHA or digest(DIRECT)!=DIRECT_SHA:
        raise ValueError('Different single-IQ waveform or native fields')
    rate,base=wavfile.read(BASE,mmap=True)
    if rate!=32000 or len(base)!=9408000:
        raise ValueError('Changed independent-date receiver sample clock')
    case=freeze_one(DATE_KEY,base,DIRECT,FIRST,fit_model.restore(weights),pcm(base),folder)
    return dict(**fit_receipt(weights),date_verifier=digest(Path(__file__)),source_wav=BASE_SHA,
                native_projection=DIRECT_SHA,site='7l4iou',cases={DATE_KEY:case})


def clock_receipt(protocol):
    clock=ROOT/protocol['eligibility_protocol']
    if digest(clock)!=protocol['eligibility_protocol_sha256']:
        raise ValueError('Different external date protocol')
    path=clock.with_name('results.json'); data=read(path)
    if data['protocol']!=protocol['eligibility_protocol_sha256']:
        raise ValueError('Unregistered date receipt')
    for file,expected in data['code'].items():
        if digest(clock.parent/file)!=expected:
            raise ValueError('Changed independently registered date evaluator')
    result=data['sites']['7l4iou']
    if result.get('speech_sha256')!=BASE_SHA or result.get('projection_sha256')!=DIRECT_SHA:
        raise ValueError('Wrong independent site or receiver waveform')
    cells=[]
    for start in protocol['start_seconds']:
        row=result['cells'].get(str(start),{})
        if row.get('qualified_window') and row.get('coverage_pass') and row.get('speech_pass'):
            if row['received']<855 or row['desired']!=950 or row['at_least_065']<4:
                raise ValueError('Cell does not satisfy the prior independent eligibility rule')
            cells.append(start)
    if cells!=result['qualified_cells']:
        raise ValueError('Different held cells or external qualification order')
    return result,cells,digest(path)


def score_verified(waves,protocol,date,cells):
    path=WORK/'public-reference-access/recordings/offline-am/7l4iou/upper.wav'
    if digest(path)!=date['am']['tracks']['upper']['wav_sha256']:
        raise ValueError('Different independently prepared AM reference')
    rate,upper=wavfile.read(path,mmap=True)
    centers=np.arange(len(upper)); lag=date['lag_in_slots']/50
    rows={}
    for cell in cells:
        begin=cell*32000; end=(cell+protocol['cell_seconds'])*32000
        rows[str(cell)]={}
        for seconds in (0,*protocol['am_displacements_seconds']):
            locations=(cell+lag+seconds)*rate+np.arange(end-begin)*rate/32000
            if locations[0]<0 or locations[-1]>=len(upper):
                raise ValueError('Independent reference outside declared sample clock')
            reference=np.interp(locations,centers,upper)
            scores={k:metric(reference,w[begin:end]) for k,w in waves.items()}
            if abs(scores['baseline']-date['cells'][str(cell)]['upper_am_estoi'][str(seconds)])>1e-10:
                raise ValueError('Timing or signed baseline differs from independent study')
            rows[str(cell)][str(seconds)]=scores
    primary=[rows[str(cell)]['0'] for cell in cells[:2]]
    mean_control={k:float(np.mean([r['received']-r[k] for r in primary])) for k in ('static','shuffled')}
    gate=(all(r['received']-r['baseline']>=protocol['gain_vs_baseline_per_primary'] and
              r['received']>r['static'] and r['received']>r['shuffled'] for r in primary) and
          all(x>=protocol['mean_gain_over_each_control'] for x in mean_control.values()))
    return dict(scores=rows,primary_cells=cells[:2],mean_gain_over_controls=mean_control,passed=gate,
                received_at_060=sum(r['0']['received']>=protocol['roadmap_estoi'] for r in rows.values()))


def score(weights,upstream_gate,upstream_sha,gate_key):
    # Read the two prerequisites before any date eligibility or target. A
    # held-training failure stops independent-date scoring even if it was sealed.
    if upstream_gate.resolve()!=(HERE/'nov28.json').resolve() or gate_key!='passed':
        raise ValueError('Expected the predeclared full November 28 gate')
    parent=read(upstream_gate,upstream_sha)
    authored=read(HERE/'fixture-results.json')
    authored_seal=read(HERE/'fixture-forecasts.json',authored['forecasts'])
    if authored_seal['weights']!=digest(weights) or authored_seal['model']!=digest(HERE/'model.py'):
        raise ValueError('Different candidate in authored and broadcast prerequisites')
    key=parent
    for component in gate_key.split('.'):
        key=key[component]
    if not isinstance(key,bool):
        raise ValueError('Nov28 prerequisite must be a registered Boolean gate')
    summary=dict(forecasts=digest(FORECAST) if FORECAST.is_file() else None,nov28_gate=key,nov28_receipt=upstream_sha,
                 reading_gate=authored['reading_gate'],fixture_scores=digest(HERE/'fixture-results.json'))
    if not (key and authored['reading_gate']):
        save(RESULT,dict(**summary,status='stopped_at_prerequisite',passed=None,independent_reference_opened=False));return
    identity=read(FORECAST)
    if identity['weights']!=authored_seal['weights'] or identity['model']!=authored_seal['model']:
        raise ValueError('Different model in date and reading seals')
    registry=read(HERE/'fixture-protocol.json',REGISTRY)['independent_date']
    with TemporaryDirectory(dir='/dev/shm') as t:
        scratch=Path(t); again=freeze(weights,scratch)
        if again!=identity:
            raise ValueError('Independent date waveform did not reproduce its signed forecast')
        waves=load_waves(DATE_KEY,scratch,identity['cases'][DATE_KEY]);date,cells,receipt=clock_receipt(registry)
        if len(cells)<2:
            save(RESULT,dict(**summary,eligibility=receipt,eligible=cells,status='fewer_than_two_eligible_cells',passed=None));return
        metrics=score_verified(waves,registry,date,cells)
        save(RESULT,dict(**summary,eligibility=receipt,eligible=cells,status='scored',**metrics))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('seal','score'))
    parser.add_argument('weights',type=Path)
    parser.add_argument('--nov28-receipt',type=Path)
    parser.add_argument('--nov28-sha256')
    parser.add_argument('--nov28-gate')
    a=parser.parse_args()
    if a.stage=='seal':
        with TemporaryDirectory(dir='/dev/shm') as t:
            save(FORECAST,freeze(a.weights,Path(t)))
    elif not all((a.nov28_receipt,a.nov28_sha256,a.nov28_gate)):
        parser.error('score requires the separately registered Nov28 gate, receipt and SHA-256')
    else:
        score(a.weights,a.nov28_receipt,a.nov28_sha256,a.nov28_gate)
