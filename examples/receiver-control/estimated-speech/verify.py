"""Check PCM sample counts, gaps, source timing and native outputs of four broadcast replays."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import wave

import numpy as np


def digest(path):
    with path.open('rb') as f:
        return file_digest(f, 'sha256').hexdigest()


def check(new, old):
    report = json.loads((new / 'report.json').read_bytes())
    prior = json.loads((old / 'report.json').read_bytes())
    if (report['source'] != prior['source'] or report['sample_pairs'] != report['consumed_sample_pairs']
            or report['audio'] != prior['audio'] or report['audio']['supplied_words'] != 0):
        raise ValueError('input extent or verified audio changed')
    combined = 'diversity' in report
    received = report['diversity'] if combined else report
    folder = new / 'estimated-speech'
    manifest = json.loads((folder / 'report.json').read_bytes())
    projection = Path(received['direct_slots']['file'])
    if digest(old / projection) != digest(new / projection) or manifest['projection_sha256'] != digest(new / projection):
        raise ValueError('received direct octets differ from the independently replayed IQ')
    with np.load(new / projection, allow_pickle=False) as z:
        idx, slots = np.where(np.sum(z['direct_octet_mask'], axis=2) == 22)
        absolute = z['ticks'][idx].astype(np.int64) * 20 + slots
    with np.load(new / received['direct_innovation']['file'], allow_pickle=False) as z:
        # The speech renderer can substitute carrier phase only on words with an observed track.
        eligible = z['known_tracks'].any(axis=(1, 2))
        track_slots = z['ticks'][eligible].astype(np.int64) * 20 + z['slots'][eligible]
    with_tracks = int(np.isin(absolute, track_slots).sum())
    coordinates, retained = [], []
    total_silence = total_samples = 0
    for row in manifest['files']:
        wav = folder / row['file']
        with wave.open(str(wav)) as f:
            if (f.getnchannels(), f.getsampwidth(), f.getframerate(), f.getnframes()) != (1, 2, 32000, row['timeline_slots'] * 640):
                raise ValueError('unexpected audio format or length')
            pcm = np.frombuffer(f.readframes(f.getnframes()), '<i2').reshape(-1, 640)
        first = row['first_native_tick'] * 20 + row['first_slot']
        covered = np.isin(np.arange(len(pcm)) + first, absolute)
        offsets = np.concatenate([np.arange(a, a + n) for a, n in row['received_ranges']])
        if (not np.array_equal(np.flatnonzero(covered), offsets) or pcm[~covered].any()
                or digest(wav) != row['sha256']):
            raise ValueError('sample positions, missing audio or delivered waveform differs')
        coordinates.append(first + offsets)
        total_samples += pcm.size
        total_silence += int((~covered).sum() * 640)
        retained.append(dict(file=row['file'], sha256=row['sha256'], samples=pcm.size,
                             first_tick=row['first_native_tick'], first_slot=row['first_slot'],
                             supported_runs=len(row['received_ranges'])))
    if (not np.array_equal(np.concatenate(coordinates), absolute) or total_silence != manifest['silence_samples']
            or total_samples - total_silence != manifest['estimated_samples']):
        raise ValueError('coverage totals differ')
    return dict(source_sha256=digest(Path(report['source'])), sample_pairs=report['sample_pairs'],
                combined_reacquisition=combined, complete_groups=received['unique_complete_counters'],
                verified_evs_words=report['audio']['supplied_words'], model_sha256=manifest['model_sha256'],
                projection_sha256=manifest['projection_sha256'], direct_slots=len(absolute),
                slots_with_known_excitation_track=with_tracks, phase_fallback_slots=len(absolute) - with_tracks,
                estimated_samples=manifest['estimated_samples'], silence_samples=total_silence,
                saturated_samples=manifest['saturated_samples'], files=retained)


def check_onsets(new, old, baseline):
    result = check(new, old)
    report = json.loads((new / 'report.json').read_bytes())
    previous = json.loads((old / 'estimated-speech/report.json').read_bytes())
    current = json.loads((new / 'estimated-speech/report.json').read_bytes())
    projection = new / report.get('diversity', report)['direct_slots']['file']
    if result['projection_sha256'] != baseline['projection_sha256'] or len(previous['files']) != len(current['files']):
        raise ValueError('different transport or playback extent')
    with np.load(projection, allow_pickle=False) as z:
        full = z['direct_octet_mask'].sum(axis=2) == 22
        group, slot = np.nonzero(full & ((z['direct_octets'][:, :, 0] & 0xfe) == 0x62))
        eligible = z['ticks'][group].astype(np.int64) * 20 + slot
    if current['glottal_span_samples'] != 256 or report['estimated_speech']['glottal_onset_slots'] != len(eligible):
        raise ValueError('wrong received onset count or sample extent')
    events = changed_samples = changed_slots = 0
    for before, after, pinned in zip(previous['files'], current['files'], baseline['files'], strict=True):
        if any(before[k] != after[k] for k in ('file','first_native_tick','first_slot','timeline_slots','received_ranges')):
            raise ValueError('playback timeline differs')
        old_wav = old / 'estimated-speech' / before['file']
        if digest(old_wav) != pinned['sha256']:
            raise ValueError('unexpected calibrated baseline')
        with wave.open(str(old_wav)) as f, wave.open(str(new / 'estimated-speech' / after['file'])) as g:
            a = np.frombuffer(f.readframes(f.getnframes()), '<i2').reshape(-1,640)
            b = np.frombuffer(g.readframes(g.getnframes()), '<i2').reshape(-1,640)
        origin = after['first_native_tick'] * 20 + after['first_slot']
        permitted = np.isin(origin + np.arange(len(a)), eligible)
        changed = a != b
        if (changed[~permitted].any() or changed[:, 255:].any() or changed[:, 0].any()
                or after['glottal_onset_slots'] != permitted.sum()):
            raise ValueError('waveform changed outside a received onset')
        events += int(permitted.sum())
        changed_samples += int(changed.sum())
        changed_slots += int(changed.any(axis=1).sum())
    if events != len(eligible) or events != current['glottal_onset_slots']:
        raise ValueError('onsets missing from the complete timeline')
    result.update(glottal_onset_slots=events, changed_slots=changed_slots, changed_samples=changed_samples,
                  glottal_saturated_samples=current['glottal_saturated_samples'])
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path, help='December 2 study root')
    p.add_argument('output', type=Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--glottal-onsets', action='store_true', help='verify local changes against the pinned baseline WAVs')
    mode.add_argument('--waveform-speech', action='store_true', help='verify the calibrated waveform-trained profile')
    args = p.parse_args()
    receiver = args.work / 'receiver'
    paired = args.work / 'simulcast-validation'
    if args.glottal_onsets:
        baseline = json.loads(Path(__file__).with_name('replays.json').read_bytes())
        data = {name:check_onsets(receiver / (name + '-onsets'), receiver / (name + '-estimated'), baseline[name])
                for name in ('3205', '6140', 'nov19')}
        data['nov28'] = check_onsets(paired / 'receiver-onsets', paired / 'receiver-estimated', baseline['nov28'])
    elif args.waveform_speech:
        baseline = json.loads(Path(__file__).with_name('replays.json').read_bytes())
        pairs = {n:(receiver/(n+'-waveform'), receiver/(n+'-estimated')) for n in ('3205','6140','nov19')}
        pairs['nov28'] = (paired/'receiver-waveform',paired/'receiver-estimated')
        data = {}
        profile = json.loads((Path(__file__).resolve().parents[3]/'models/received-waveform-speech-v1.json').read_bytes())
        for name, (new, old) in pairs.items():
            row = check(new, old)
            current = json.loads((new/'estimated-speech/report.json').read_bytes())
            if (current['waveform_profile_sha256'] != profile['sha256']
                    or any(row[k] != baseline[name][k] for k in ('projection_sha256','estimated_samples','silence_samples','direct_slots'))):
                raise ValueError('different waveform model or native playback extent')
            data[name] = dict(**row, waveform_profile_sha256=profile['sha256'], gain=profile['gain'])
    else:
        data = {name:check(receiver / (name + '-estimated'), receiver / (name + '-windows')) for name in ('3205', '6140', 'nov19')}
        data['nov28'] = check(paired / 'receiver-estimated', paired / 'receiver')
    with args.output.open('x') as f:
        f.write(json.dumps(data, indent=2, allow_nan=False) + '\n')
