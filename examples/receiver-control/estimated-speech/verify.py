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


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path, help='December 2 study root')
    p.add_argument('output', type=Path)
    args = p.parse_args()
    receiver = args.work / 'receiver'
    data = {name:check(receiver / (name + '-estimated'), receiver / (name + '-windows')) for name in ('3205', '6140', 'nov19')}
    paired = args.work / 'simulcast-validation'
    data['nov28'] = check(paired / 'receiver-estimated', paired / 'receiver')
    with args.output.open('x') as f:
        f.write(json.dumps(data, indent=2, allow_nan=False) + '\n')
