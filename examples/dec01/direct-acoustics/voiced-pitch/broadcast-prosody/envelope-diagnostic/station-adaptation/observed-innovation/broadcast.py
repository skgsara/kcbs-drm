"""Seal and score the low-band waveform correction if station support passes."""
import argparse
import statistics
from pathlib import Path

from residual import HERE, STATION, MODES, broadcast, digest, model, predict, rawhash, read, save, signed
from evaluate_station import scorer


def required():
    support = read(HERE / 'support.json')
    if not support['passed']:
        raise ValueError('Held station support criterion failed')
    return digest(HERE / 'support.json')


def freeze():
    evidence = required()
    m = model(); cases = {}
    for name in ('nov28','kss','fleurs'):
        rec = broadcast(name)
        pred, _ = predict(rec,m)
        arms = {}
        for arm in MODES:
            wave, health = signed(rec,pred[arm])
            arms[arm] = dict(pcm=rawhash(wave),**health)
        cases[name] = dict(coverage=rec['coverage'],baseline=rawhash(rec['base']),arms=arms)
    save(HERE / 'forecast.json',dict(code=digest(Path(__file__)),support=evidence,cases=cases))



def score():
    evidence = required(); seal=read(HERE/'forecast.json')
    assert seal['support']==evidence and seal['code']==digest(Path(__file__))
    ev=scorer(); m=model(); cases={}; gates={}
    old=read(STATION/'results.json')
    for name, frozen in seal['cases'].items():
        rec=broadcast(name); pred,_=predict(rec,m)
        assert rawhash(rec['base'])==frozen['baseline']
        waves={'baseline':rec['base']}
        for arm in MODES:
            wave,health=signed(rec,pred[arm]); waves[arm]=wave
            assert dict(pcm=rawhash(wave),**health)==frozen['arms'][arm]
        if name=='nov28':
            panel, refs = ev.radio_scores(waves)
            for side, tables in panel.items():
                primary=[tables['panels'][f'{a}-{b}'] for a,b in ev.PANELS[:2]]
                for interval, details in tables['panels'].items():
                    assert abs(details['estoi']['baseline']-old['radio'][side]['panels'][interval]['estoi']['received'])<1e-10
                gates[side] = (tables['primary_mean_gain']>=.002 and tables['secondary_duration_weighted_gain']>0 and
                               all(r['estoi']['received']>max(r['estoi'][a] for a in ('baseline','rotated','shuffled')) for r in primary))
            cases[name]=dict(radio=panel,references=refs)
        else:
            case=ev.held_scores(name,waves)
            for k,r in case['estoi'].items():
                assert abs(r['baseline']-old['cohorts'][name]['estoi'][k]['received'])<1e-10
            case['paired_vs_pulse_shuffled']=statistics.median(r['received']-r['shuffled'] for r in case['estoi'].values())
            gates[name]=case['paired_median']>0
            cases[name]=case
    save(HERE/'results.json',dict(seal=digest(HERE/'forecast.json'),cases=cases,gates=gates,accepted=all(gates.values())))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('freeze','score'))
    {'freeze':freeze,'score':score}[parser.parse_args().stage]()
