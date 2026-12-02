"""Check previously sealed partial-word fields against another radio at native time."""
import argparse
from pathlib import Path

import numpy as np

from gaps import HERE, digest, fields, projection, read, save, wire_checks


def compare(source, peer, displacement):
    sealed = read(source / 'receipt.json')
    artifact = source / 'fields.npz'
    assert digest(artifact) == sealed['fields']
    report, tr, pc, pw, pm = projection(peer)
    assert report['iq_sha256'] != sealed['input']
    with np.load(artifact,allow_pickle=False) as z:
        coords = z['native_words']
        words, mask = z['direct_octets'], z['direct_columns']
        pulses, known = z['pulses'], np.unpackbits(z['known_samples'], axis=-1).astype(bool)
        pitch, bands = z['pitch_lag'], z['high_band_q1']
    target = coords + displacement
    ix = np.searchsorted(pc,target)
    found = ix < len(pc)
    found[found] = (pc[ix[found]] == target[found]) & (pm[ix[found]].sum(axis=1) == 22)
    ix = ix[found]
    p, k, f, b = fields(pw[ix], pm[ix])
    # A wrong-time word may take a different codec branch. Count comparability
    # separately. At the true coordinate the fuller word must support all fields.
    def counts(a, lhs_known, ref, rhs_known):
        both = lhs_known & rhs_known
        return dict(source_values=int(lhs_known.sum()), comparable=int(both.sum()),
                    differing=int(np.count_nonzero(a[both] != ref[both])))
    data = dict(displacement_words=displacement, partial_to_complete_words=int(found.sum()),
                native_words=coords[found].tolist(),
                octets=counts(words[found],mask[found],pw[ix],pm[ix]),
                excitation=counts(pulses[found],known[found],p,k),
                nonzero_excitation=counts(pulses[found],known[found] & (pulses[found]!=0),p,k),
                pitch_periods=counts(pitch[found],np.isfinite(pitch[found]),f,np.isfinite(f)),
                band_levels=counts(bands[found],bands[found]>=0,b,b>=0))
    if displacement == 0:
        data['witnesses_on_independent_full_words'] = wire_checks(tr, pc[ix], pw[ix],pm[ix])
        for key in ['octets','excitation','nonzero_excitation','pitch_periods','band_levels']:
            assert data[key]['differing'] == 0 and data[key]['source_values'] == data[key]['comparable']
    return data


def run(member, edogawa, output):
    result = dict(protocol=digest(HERE/'protocol.md'), code=digest(Path(__file__)))
    for name,other in [('member',edogawa),('edogawa',member)]:
        source = HERE / name
        result[name] = dict(sealed=digest(source/'fields.npz'), matched=compare(source,other,0),
                            shifted=compare(source,other,1))
    save(output,result)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('member','edogawa','output'):
        p.add_argument(key,type=Path)
    args=p.parse_args()
    run(args.member,args.edogawa,args.output)
