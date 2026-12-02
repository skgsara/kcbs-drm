"""Date native tick intervals from finite IQ without access to audio or payloads."""
from datetime import datetime, timezone
from hashlib import file_digest
from itertools import combinations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TICK = .4
GUARD = 1.2
DRIFT = 50e-6


def epoch(text):
    return datetime.fromisoformat(text.replace('Z','+00:00')).timestamp()


def iso(num):
    return datetime.fromtimestamp(num,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')


def measurements(meta, target):
    rows={}
    for name,v in meta.items():
        # Timestamp of the nominal beginning of this complete unit. The two edges
        # allow one full group for block support and receiver/transmitter latency.
        front_epoch=epoch(v['sample_zero_utc'])
        duration=v['pairs']/v['rate_hz']
        span=TICK*(v['last_tick']+1-v['first_tick'])
        tol=v['clock_label_allowance_s']
        assert duration>=span
        offset=TICK*(v['first_tick']-target)
        lo=front_epoch-offset-tol-GUARD
        hi=front_epoch-offset+duration-span+tol+GUARD
        rows[name]=dict(date=v['sample_zero_utc'][:10],position=offset, bounds=[lo,hi],
            span_s=span,duration_s=duration,edge_slack_s=duration-span)
    return rows


def estimate(rows,at,drift):
    # In the excess over nominal seconds, a bounded instantaneous rate error
    # gives a Lipschitz function. These are its sharp interval constraints at at.
    intervals=[(q['bounds'][0]-abs(q['position']-at)*drift,
                q['bounds'][1]+(abs(q['position']-at)+q['span_s'])*drift) for q in rows.values()]
    lo=max(z[0] for z in intervals);hi=min(z[1] for z in intervals)
    return (lo,hi) if lo<=hi else None


def minimum_rate(rows):
    minimum=0.
    for p,q in combinations(rows.values(),2):
        distance=abs(q['position']-p['position'])
        for a,b in ((p,q),(q,p)):
            minimum=max(minimum,(a['bounds'][0]-b['bounds'][1])/(distance+b['span_s']))
    return minimum


def civil(interval,at=0):
    return [iso(t+at) for t in interval] if interval else None


def compute(source):
    observations=source['anchors']
    target=source['target']
    rows=measurements(observations,target['first_tick'])
    full=estimate(rows,0.,DRIFT)
    if minimum_rate(rows)>DRIFT or not full:
        raise ValueError('Anchor intervals contradict the stated drift allowance')
    dates=sorted({v['date'] for v in rows.values()})
    validation={}
    for date in dates:
        training={n:v for n,v in rows.items() if v['date']!=date}
        held={n:v for n,v in rows.items() if v['date']==date}
        predictions={}
        for name,row in held.items():
            lower,upper=estimate(training,row['position'],DRIFT)
            actual_low,actual_high=row['bounds']
            actual_high+=row['span_s']*DRIFT
            overlap=min(upper,actual_high)-max(lower,actual_low)
            predictions[name]=dict(predicted_first_tick_utc=civil([lower,upper],row['position']),
                own_first_tick_utc=civil([actual_low,actual_high],row['position']),intervals_intersect=overlap>=0,
                distance_if_disjoint_s=max(0.,-overlap))
        validation[date]=dict(target=estimate(training,0.,DRIFT),held=predictions)
    # Enclose every prediction after deleting any single complete date.
    span=(min(a['target'][0] for a in validation.values()),max(a['target'][1] for a in validation.values()))
    slack=target['pairs']/target['rate_hz']-.4*(target['last_tick']+1-target['first_tick'])
    # Full-duration interval also admits the guard, relative drift and native
    # first/last positioning uncertainty. It is conditional on a contiguous file.
    edge_guard=GUARD+target['pairs']/target['rate_hz']*DRIFT
    start=(span[0]-slack-edge_guard,span[1]+edge_guard)
    end=tuple(a+target['pairs']/target['rate_hz'] for a in start)
    for val in validation.values():
        val['target_first_word_utc']=civil(val.pop('target'))
    checks={k:{'native_span_s':v['span_s'],'source_duration_s':v['duration_s'],'acquisition_or_trimming_slack_s':v['edge_slack_s'],
               'nominal_target_utc':civil(v['bounds'])} for k,v in rows.items()}
    return dict(native_tick_s=TICK,native_word_s=.02,edge_guard_s=GUARD,primary_drift_ppm=DRIFT*1e6,
                target_word=target['first_tick']*20,target_input_seconds=target['pairs']/target['rate_hz'],
                target_internal_native_span_s=(target['last_tick']+1-target['first_tick'])*TICK,target_edge_slack_s=slack,
                observations=checks,min_compatible_variable_rate_error_ppm=minimum_rate(rows)*1e6,
                all_dates_target_first_word_utc=civil(full),leave_one_date_out=validation,
                one_date_deleted_envelope_first_word_utc=civil(span),
                one_date_deleted_envelope_sample_zero_utc=civil(start),one_date_deleted_envelope_eof_utc=civil(end),
                allowed_drift_sensitivity={str(ppm):civil(estimate(rows,0.,ppm*1e-6))
                                           if minimum_rate(rows)<=ppm*1e-6 else None for ppm in (0,10,20,50,100,250)})


if __name__=='__main__':
    path=HERE/'anchors.json'
    result=compute(json.loads(path.read_bytes()))
    with path.open('rb') as fd: result['anchors_sha256']=file_digest(fd,'sha256').hexdigest()
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
