"""Compare --reacquire to ordinary invocation and three whole-file passes on a single original IQ."""
import argparse
import json
from pathlib import Path
import sys

from check import checked_snapshot, compare

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'dec01/direct-acoustics'))
from check_reception import receipt, sha256
from direct_kcbs_text import kcbs_identity
from inspect_drm_signalling import inspect_file


def summarize(directory, default):
    checked = receipt(directory, default)
    info = checked['diversity']
    return dict(complete_groups=info['complete_groups'], generic_pitch_changes=info['generic_pitch']['exact_lag_changes'],
                gain_subframes=info['gain_bounds']['bounded_subframes'],
                filter_endpoints=info['lsf_endpoint_bounds']['frames_with_bounds'],
                glottal_impulses=info['transition_glottal']['slots_with_prototype'],
                noisy_audio_frames=info['gsc_excitation']['slots_with_fields'],
                verified_words=info['verified_words'], verified_text_records=info['assembled_text']['records'],
                matching_default_primary_files=len(checked['default_command']['matching_primary_files']))


def run(default, three, windows):
    report = json.loads((windows / 'report.json').read_bytes())
    source = Path(report['source'])
    for directory in (default, three):
        other = json.loads((directory / 'report.json').read_bytes())
        if any(other[k] != report[k] for k in ('source', 'sample_pairs', 'consumed_sample_pairs', 'source_bytes', 'dream')):
            raise ValueError('receiver runs used a different recording, extent or native executable')
    expected = json.loads((HERE / 'result.json').read_text())['recordings']
    base, combined = (directory / 'diversity/transport' for directory in (three, windows))
    snapshots = {}
    checks = compare(checked_snapshot(base, snapshots), checked_snapshot(combined, snapshots))
    iq_hash = sha256(source)
    public = next((r for r in expected.values() if r['iq_sha256'] == iq_hash), None)
    if public and any(sha256(combined / name) != h for name, h in public['repeated_final_hashes'].items()):
        raise ValueError('integrated exports differ from the independent acquisition experiment')
    for window in report['diversity']['reacquisition_windows']:
        rf = windows / window['directory'] / 'rf'
        included = window['identity_accepted']
        fac = inspect_file(rf / 'signalling.bits')['fac_services'] if (rf / 'signalling.bits').exists() else []
        if fac != window['services'] or kcbs_identity(fac) != included:
            raise ValueError('window service record disagrees with received FAC')
    return dict(iq_name=source.name, iq_sha256=iq_hash, sample_pairs=report['sample_pairs'], sample_rate=report['sample_rate_hz'],
                dream_sha256=sha256(Path(report['dream'])), three=summarize(three, default),
                reacquired=summarize(windows, default), complete_native_comparison=checks['byte_comparisons'],
                new_group_counters=checks['added_group_counters'], additional_direct_bits=checks['gains']['direct_bits'],
                radio_windows=len(report['diversity']['reacquisition_windows']),
                matched_independent_study=public is not None, packets_sha256=sha256(combined / 'packets.npz'),
                direct_slots_sha256=sha256(combined / 'direct-slots.npz'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('default', type=Path)
    parser.add_argument('three', type=Path)
    parser.add_argument('windows', type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.default, args.three, args.windows), indent=2))
