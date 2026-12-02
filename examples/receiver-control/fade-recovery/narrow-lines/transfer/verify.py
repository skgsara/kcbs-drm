"""Replay the transport witnesses and compare the filtered union with the standard receiver."""
import argparse
import json
from pathlib import Path

import numpy as np

from transfer import DREAM, HERE, OUT, ROOT, check_protocol, checked_snapshot, confirmed, read, save, sha, sources
from run import compare, new_snapshot, stats
from receive_drm_iq import receive


def compare_direct(before, after):
    with np.load(before / 'direct-slots.npz', allow_pickle=False) as a, np.load(after / 'direct-slots.npz', allow_pickle=False) as b:
        at, bt = a['ticks'], b['ticks']
        ix = np.searchsorted(bt, at)
        if (ix >= len(bt)).any() or not np.array_equal(bt[ix], at):
            raise ValueError('A previously received tick is absent')
        mask, new_mask = a['direct_octet_mask'], b['direct_octet_mask'][ix]
        if (mask & ~new_mask).any() or not np.array_equal(a['direct_octets'][mask], b['direct_octets'][ix][mask]):
            raise ValueError('Direct received octets changed')
        return dict(retained_octets=int(mask.sum()), added_octets=int(b['direct_octet_mask'].sum()-mask.sum()))


def verify(before, after, cache):
    prior, final = checked_snapshot(before, cache), checked_snapshot(after, cache)
    comparison = compare(prior, final)
    added = sorted(final.packets.keys() - prior.packets.keys())
    return dict(baseline=stats(before, prior), combined=stats(after, final),
                comparison=comparison, direct=compare_direct(before, after),
                added_units=sorted(final.units.keys()-prior.units.keys()),
                packets=[dict(tick=t, ordinal=i, payload_hex=final.packets[t,i].hex(),
                              witnesses=sorted(Path(p).parent.parent.name for p in final.witnesses[t,i])) for t,i in added])


def run(name, source):
    folder = OUT / name
    study = read(folder/'survey.json')
    initial = read(folder/'result.json')
    if initial['survey'] != sha(folder/'survey.json') or initial['source'] != sha(source):
        raise ValueError('Different source or survey')
    if initial['status'] != 'tested':
        return
    cache = {}
    small = verify(folder/'base-union/transport', folder/'filter-union/transport', cache)
    if json.loads(json.dumps(small['comparison'])) != initial['combined']['retention']:
        raise ValueError('Rechecked paired native passes disagree')
    checked = dict(centred=small)
    if small['added_units']:
        receiver = folder/'comprehensive'
        if not (receiver/'report.json').exists():
            receive(source, receiver, DREAM, ROOT/'work/evs_gcc_independent/EVS_dec', recover_fades=True)
        report = read(receiver/'report.json')
        if Path(report['source']).resolve() != source.resolve() or report['consumed_sample_pairs'] != study['input_pairs']:
            raise ValueError('Comprehensive receiver read another input or extent')
        native = report['diversity']
        fade = native.get('fade_recovery', {})
        if native['status'] != 'combined' or fade.get('status') != 'combined' or fade['centered_iq_sha256'] != study['centered_sha256']:
            raise ValueError('Incomplete comprehensive baseline or other corrected source')
        records = native['passes'] + native['reacquisition_windows'] + fade['passes']
        paths = [confirmed(receiver/p['directory']) for p in records if p.get('identity_accepted',True) and p['native_rows']]
        # The two centred baseline traces are the same settings as the standard fade passes.
        for record,pass_record in zip(initial['baseline_profiles'],fade['passes'],strict=True):
            if record.get('msc_sha256') is not None and record['msc_sha256'] != sha(confirmed(receiver/pass_record['directory'])):
                raise ValueError('Standard centred pass produced different MSC bytes')
        for profile in ('wiener','linear-time'):
            arm=folder/('filtered-'+profile)
            record=read(arm/'arm.json')
            if record['accepted'] and record['native_rows']:
                path=confirmed(arm)
                if sha(path)!=record['msc_sha256']:
                    raise ValueError('Changed filtered MSC')
                paths.append(path)
        before = receiver/'diversity/transport'
        union = folder/'comprehensive-filter-union'
        if not union.exists():
            new_snapshot(union, paths, checked_snapshot(before,cache), cache)
        checked['comprehensive'] = verify(before, union/'transport',cache)
        checked['comprehensive']['receiver_report_sha256'] = sha(receiver/'report.json')
        checked['comprehensive']['accepted_msc_traces'] = len(paths)-sum(r['accepted'] and bool(r['native_rows']) for r in initial['filtered_profiles'])
        checked['comprehensive']['reacquisitions'] = len(native['reacquisition_windows'])
    save(folder/'verified.json', checked)
    for arm, pair in checked.items():
        print(name,arm,pair['comparison']['gains'],flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('names',nargs='*')
    args = ap.parse_args()
    check_protocol()
    inputs = sources()
    for name in args.names or inputs:
        run(name,inputs[name])
