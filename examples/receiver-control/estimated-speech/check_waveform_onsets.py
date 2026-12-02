"""Check that enabling received onsets on waveform-profile playback changes only their support."""
import argparse
import json
from pathlib import Path

from verify import check_onsets, digest

HERE = Path(__file__).resolve().parent


def check_combined(waveform, combined):
    baseline = json.loads((HERE/'waveform-replays.json').read_bytes())['nov28']
    before = json.loads((waveform/'report.json').read_bytes())
    after = json.loads((combined/'report.json').read_bytes())
    for report in (before, after):
        if (report['status'] != 'transport_only' or
                report['estimated_speech']['waveform_profile_sha256'] != baseline['waveform_profile_sha256']):
            raise ValueError('both complete IQ runs must select the pinned waveform correction')
    if 'glottal_onset_slots' in before['estimated_speech'] or 'glottal_onset_slots' not in after['estimated_speech']:
        raise ValueError('unexpected onset switches')
    result = check_onsets(combined, waveform, baseline)
    for key in ('source_sha256','projection_sha256','direct_slots','estimated_samples','silence_samples'):
        if result[key] != baseline[key]:
            raise ValueError(f'waveform replay mismatch: {key}')
    return dict(**result, waveform_profile_sha256=baseline['waveform_profile_sha256'],
                baseline_wav_sha256=baseline['files'][0]['sha256'],
                baseline_saturated_samples=baseline['saturated_samples'],
                compared_samples=sum(f['samples'] for f in result['files']),
                checked_onset_window='only samples 1 through 254 (inclusive) can change in a tracked 640-sample slot',
                baseline_receipt_sha256=digest(HERE/'waveform-replays.json'))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('waveform',type=Path)
    p.add_argument('combined',type=Path)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    result = check_combined(args.waveform,args.combined)
    with args.output.open('x') as f:
        json.dump(result, f, indent=2,allow_nan=False)
        f.write('\n')
