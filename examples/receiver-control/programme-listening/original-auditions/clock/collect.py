"""Read only timestamp, file geometry, and CRC-accepted native coordinate metadata."""
from datetime import datetime, timezone
from hashlib import file_digest
import json
from pathlib import Path
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
WORK = ROOT/'work/dec02-spectrum'
CAPTURE = ROOT/'work/captures'
SHORT = ROOT/'work/dec01-iq/nov27-research'
EDO = ROOT/'examples/nov27/validation/swb-gsc'
THE13 = ROOT/'examples/nov28/yokohama-1300/results/peer'


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open('rb') as fd:
        return file_digest(fd,'sha256').hexdigest()


def pin(path):
    return dict(path=str(path.relative_to(ROOT)),sha256=sha(path))


def bounds(path):
    with np.load(path,allow_pickle=False) as data:
        if 'packet_ok' in data.files:
            ticks = data['ticks'][data['packet_ok'].all(axis=1)]
        else:
            ticks = 3*data['counters'].astype(np.int64)+data['phases']
    ticks = np.unique(ticks)
    if len(ticks)<2:
        raise ValueError(f'Insufficient complete native units in {path}')
    return dict(first_tick=int(ticks[0]),last_tick=int(ticks[-1]),complete_units=len(ticks),native_archive=pin(path))


def receiver(folder):
    meta=read(folder/'report.json')
    projection=meta.get('diversity',{}).get('direct_slots') or meta['direct_slots']
    result=bounds((folder/projection['file']).with_name('packets.npz'))
    result['receiver_report']=pin(folder/'report.json')
    return result


def wav_anchor(iq,clock,folder,source_name=None,release=None):
    with wave.open(str(iq),'rb') as w:
        if w.getnchannels()!=2 or w.getsampwidth()!=2:
            raise ValueError('Expected signed 16-bit stereo IQ')
        pairs,rate=w.getnframes(),w.getframerate()
    row=dict(iq=pin(iq),source_name=source_name or iq.name,pairs=pairs,rate_hz=rate,
             sample_zero_utc=clock,time_source='UTC filename, one-second precision',clock_label_allowance_s=1.,
             **receiver(folder))
    if release:
        record=next(x for x in release['files'] if x['asset']==row['source_name'])
        assert (record['sha256'],record['wav']['sample_frames'],record['wav']['rate_hz'])==(row['iq']['sha256'],pairs,rate)
        row['release_asset']=record['download_url']
    return row


def collect():
    catalog=read(SHORT/'samples.json')
    march=next((ROOT/'recordings').glob('*19_53_42Z*'))
    nov15=next(CAPTURE.glob('*11-15T10*'))
    nov27=next(SHORT.glob('*3205kHz_IQ.wav'))
    data={
        'march16':wav_anchor(march,'2026-03-16T19:53:42Z',WORK/'march-signon/listen/radio'),
        'nov15':wav_anchor(nov15,'2026-11-15T10:58:00Z',WORK/'broadcast-prosody/current-3205/radio',release=catalog),
        'nov27-0617':wav_anchor(nov27,'2026-11-27T06:17:22Z',SHORT/'rf-3205',release=catalog),
        'nov27-1317':wav_anchor(WORK/'long-broadcast/3205.wav','2026-11-27T13:17:09Z',
                          WORK/'programme-listening/nov27-centered/radio','30min-2026-11-27T13_17_09Z_3205.00_iq.wav',catalog)}
    live=read(EDO/'live-receipt.json')
    c=live['capture']
    iq=next(EDO.glob('*iq48.flac'))
    assert live['iq_flac_sha256']==sha(iq)
    data['nov28-0002']=dict(iq=pin(iq),source_name=iq.name,pairs=c['complex_pair_half_open_range'][1],rate_hz=c['rate_hz'],
        sample_zero_utc=c['source_clock_first_sample_estimate_utc'],time_source='Edogawa receiver packet timestamps',
        clock_label_allowance_s=.001,raw_iq_sha256=c['wav_sha256'],clock_receipt=pin(EDO/'live-receipt.json'),
        **bounds(EDO/'edogawa-data-units.npz'))
    c=read(THE13/'capture-seal.json')
    j,ns=c['first_receiver_anchor']
    rate=c['sample_rate']
    a,ts=c['last_receiver_anchor']
    t0=ns*1e-9-j/rate
    assert abs(t0-(ts*1e-9-a/rate)) < .001 and c['timestamp_jumps_over_one_sample']==0
    data['nov28-1300']=dict(iq=c['files']['original.wav'],source_name='20261128T1300Z-edogawa-6140khz-iq48.wav',
        pairs=c['sample_pairs'],rate_hz=rate,sample_zero_utc=datetime.fromtimestamp(t0,timezone.utc).isoformat(),
        time_source='Edogawa receiver packet timestamps',clock_label_allowance_s=.001,
        clock_receipt=pin(THE13/'capture-seal.json'),**bounds(THE13/'data_units.npz'))
    base=WORK/'broadcast-prosody/current-6140'
    original=read(base/'report.json')
    target=dict(iq=pin(CAPTURE/'6140you.wav'),pairs=original['consumed_sample_pairs'],rate_hz=original['sample_rate_hz'],
                receipt=pin(base/'report.json'),**receiver(base/'radio'))
    assert target['iq']['sha256']==original['iq_sha256'] and target['first_tick']*20==2627422500
    return dict(anchors=data,target=target)


if __name__=='__main__':
    (HERE/'anchors.json').write_text(json.dumps(collect(),indent=2)+'\n')
