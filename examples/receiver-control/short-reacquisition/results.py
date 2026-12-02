"""Summarize both independent receptions, comparing each RF trace and transport archive."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import soundfile as sf

import prefix
import run


def capture(stage, name):
    trial_dirs = [run.WORK / stage / trial / name for trial in ('first', 'repeat')]
    results = [run.read(path / 'result.json') for path in trial_dirs]
    first, repeat = results
    key = {'': 'windows', 'prefix': 'passes'}.get(stage, 'profiles')
    if first[key] != repeat[key]:
        raise ValueError(f'{stage} {name}: RF trace, identity or source coordinates differ in replay')
    columns = ('packets', 'units', 'groups', 'complete_direct_words', 'direct_bits')
    summaries = {}
    for kind in ('baseline', 'full', 'combined'):
        if kind not in first:
            continue
        if first[kind] != repeat[kind]:
            raise ValueError(f'{stage} {name}: accepted transport diverged')
        summaries[kind] = {k: first[kind][k] for k in columns}
    recorded = dict(protocol_sha256=first['protocol_sha256'], source_sha256=first['source_sha256'],
                    results_sha256=[run.sha(p/'result.json') for p in trial_dirs],
                    replay_trace_count=len(first[key]), replay_trace_ledger_sha256=sha256(
                        json.dumps(first[key], sort_keys=True).encode()).hexdigest(),
                    combined_archives=first['combined']['hashes'], counts=summaries)
    if stage in ('', 'prefix'):
        recorded['contributions_in_fixed_start_then_profile_order'] = [
            dict(start_seconds=p['start_seconds'], profile=p['profile'],
                 new_packets=p['new_packets_in_fixed_schedule_order'], msc_sha256=p['msc_sha256'])
            for p in first[key] if p.get('new_packets_in_fixed_schedule_order', 0)]
    if stage == 'channel':
        samples = [sf.read(p/'channel-12k.wav', dtype='float32') for p in trial_dirs]
        if samples[0][1] != samples[1][1] or not np.array_equal(samples[0][0], samples[1][0]):
            raise ValueError('narrowband frontend differed between trials')
        recorded['channel_float32_le_iq_sha256'] = sha256(samples[0][0].astype('<f4').tobytes()).hexdigest()
    return recorded


def rendered():
    rows = {}
    for name, old in run.RAW.items():
        source = {}
        for key, directory in [('previous', run.BASE/old/'receiver'), ('short_windows', run.WORK/'integrated'/name)]:
            report = run.read(directory/'report.json')
            if report['status'] != 'transport_only' or report['audio']['supplied_words'] != 0:
                raise ValueError('unexpected programme decode status')
            output = dict(accepted_text_records=report['diversity']['assembled_text']['records'],
                          examined_text_blocks=report['diversity']['assembled_text']['blocks_checked'],
                          programme_words=report['audio']['supplied_words'])
            for arm in ('estimated_speech', 'estimated_music'):
                result = report[arm]
                paths = [directory/p for p in result['files']]
                frames = [sf.info(path) for path in paths]
                if (sum(f.frames for f in frames) != result['estimated_samples'] + result['silence_samples']
                        or any(f.samplerate != 32000 or f.channels != 1 for f in frames)):
                    raise ValueError('playback length, rate or channel mismatch')
                output[arm] = dict(estimated_samples=result['estimated_samples'], gap_samples=result['silence_samples'],
                                   rate_hz=32000, wav_sha256=[run.sha(path) for path in paths])
            source[key] = output
        rows[name] = source
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--playback', action='store_true', help='summarize rendered WAVs from both raw inputs')
    args = p.parse_args()
    if args.playback:
        run.save(args.output, rendered())
        return
    results = {stage or 'short': {name: capture(stage, name) for name in
               (prefix.SOURCES if stage == 'prefix' else run.PINS)} for stage in ('', 'prefix', 'frequency', 'channel')}
    run.save(args.output, results)


if __name__ == '__main__':
    main()
