"""Compare native, CRC-accepted transport from two profile sets on one original IQ."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from direct_kcbs_text import kcbs_identity
from project_evs_group import DIRECT_COLUMNS

# Receiver exports validated when the experiment was registered.
FIELD_EXPORTS = ('direct_slots', 'direct_acoustics', 'estimated_tcx_music_level', 'direct_lsf_residual',
                 'direct_lsf_endpoint_bounds', 'direct_voiced_pitch', 'direct_generic_pitch', 'estimated_voiced_pitch',
                 'direct_gsc_envelope', 'direct_innovation', 'direct_gain_bounds', 'direct_hq_switch',
                 'direct_transition_glottal')


def digest(path):
    h = sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read_run(directory):
    report = json.loads((directory / 'report.json').read_bytes())
    assembly = report['diversity']
    if report['consumed_sample_pairs'] != report['sample_pairs'] or assembly['status'] != 'combined':
        raise ValueError('incomplete receiver or missing diversity assembly')
    folder = directory / assembly['transport_directory']
    transport = json.loads((folder / 'report.json').read_bytes())
    if transport['conflicting_data_units']:
        raise ValueError('assembly contains conflicting data units')
    native = {}
    for p in assembly['passes']:
        rf = directory / p['directory'] / 'rf'
        manifest = json.loads((rf / 'manifest.json').read_bytes())
        if (not kcbs_identity(p['services']) or manifest['returncode'] or manifest['start_sample']
                or manifest['sample_count'] != manifest['source_frames']
                or manifest['reception_profile'] != p['profile']):
            raise ValueError('an estimator failed service, settings or whole-file checks')
        native[p['profile']] = dict(settings=manifest['receiver_settings'], crc_packets=p['crc_valid_packets'],
                                     msc_sha256=digest(rf / 'msc.bin'))
    with np.load(folder / 'packets.npz', allow_pickle=False) as z:
        rows, ordinals = np.nonzero(z['packet_ok'])
        ticks, wire = z['ticks'][rows], z['packets'][rows, ordinals]
        packets = dict(zip((4 * ticks + ordinals).tolist(), map(bytes, wire), strict=True))
    with np.load(folder / 'direct-slots.npz', allow_pickle=False) as z:
        mask = z['direct_octet_mask'][:, :, DIRECT_COLUMNS]
        row, slot = np.nonzero(mask.all(axis=2))
        slots = set((20 * z['ticks'][row] + slot).tolist())
        direct_octets = int(mask.sum())
    with np.load(folder / 'groups.npz', allow_pickle=False) as z:
        groups = set(z['counters'].tolist())
    return dict(source=Path(report['source']), sample_pairs=report['sample_pairs'], native=native,
                units=assembly['crc_valid_assigned_units'], groups=groups, complete_direct_slots=slots,
                direct_octets=direct_octets, packets=packets, text_records=assembly['assembled_text']['records'],
                verified_words=assembly['coverage']['supplied_audio_words'],
                endpoint_frames=assembly['direct_lsf_endpoint_bounds']['frames_with_bounds'],
                exact_lag_changes=assembly['direct_generic_pitch']['exact_lag_changes'],
                partial_gain_subframes=assembly['direct_gain_bounds']['bounded_subframes'],
                output_sha256={key: digest(directory / assembly[key]['file']) for key in FIELD_EXPORTS
                               if 'file' in assembly[key]},
                packets_sha256=digest(folder / 'packets.npz'))


def coverage(run):
    keys = ('units', 'direct_octets', 'endpoint_frames', 'exact_lag_changes', 'partial_gain_subframes',
            'text_records', 'verified_words')
    return dict(**{k: run[k] for k in keys}, complete_groups=len(run['groups']),
                complete_direct_slots=len(run['complete_direct_slots']), packets=len(run['packets']))


def compare(original, extended, replay=None):
    a, b = read_run(original), read_run(extended)
    if (a['source'] != b['source'] or a['sample_pairs'] != b['sample_pairs'] or len(a['native']) != 3
            or len(b['native']) != 5 or any(b['native'][k] != v for k, v in a['native'].items())):
        raise ValueError('expected replays of the same original IQ with identical first three estimators')
    p, q = a['packets'], b['packets']
    overlap = p.keys() & q.keys()
    added = sorted(q.keys() - p.keys())
    result = dict(iq=a['source'].name, iq_sha256=digest(a['source']), sample_pairs=a['sample_pairs'],
                  three=coverage(a), five=coverage(b), native=b['native'],
                  shared_packet_ordinals=len(overlap), different_shared_payloads=sum(p[k] != q[k] for k in overlap),
                  missing_packet_ordinals=len(p.keys() - q.keys()), new_packet_ordinals=len(added),
                  new_complete_counters=sorted(b['groups'] - a['groups']),
                  missing_complete_counters=sorted(a['groups'] - b['groups']),
                  new_complete_direct_slots=len(b['complete_direct_slots'] - a['complete_direct_slots']),
                  missing_complete_direct_slots=len(a['complete_direct_slots'] - b['complete_direct_slots']),
                  new_packets_by_ordinal=np.bincount(np.asarray(added, dtype=int) % 4, minlength=4).tolist(),
                  packets_sha256=b['packets_sha256'], five_profile_output_sha256=b['output_sha256'])
    if replay:
        c = read_run(replay)
        if c != b:
            raise ValueError('independent five-profile replay differs')
        result['independent_replay_identical'] = True
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('three', type=Path)
    parser.add_argument('five', type=Path)
    parser.add_argument('--replay', type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.three, args.five, args.replay), ensure_ascii=False, indent=2))
