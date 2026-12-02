"""Freeze native group-six information without an acoustic reference."""
from functools import lru_cache
import json
import sys

import numpy as np

from stock import HERE, OUT, build, digest
from receive import STREAMS
from read import read

sys.path.insert(0,str(HERE/'range'))
from ranks import candidates

PROTOCOL = 'fddf3a64b76979c7bd92572e59177ab528d228df2cbc47a25f355dc0410fea1e'


class Reader:
    def __init__(self):
        self.tables = build()

    @lru_cache(maxsize=2048)
    def summarize(self, k, packed):
        selected = np.frombuffer(packed,dtype='<i2')
        vec = self.tables[k][:,selected,:].reshape(-1,16).astype(float)
        unit = vec / np.linalg.norm(vec,axis=1,keepdims=True)
        energy = (unit**2).mean(axis=0)
        support = vec != 0
        possible = support.any(axis=0)
        required = support.all(axis=0)
        shared = np.all(vec == vec[0], axis=0) & required
        first = support.argmax(axis=1)
        # Shortest (then lowest-frequency) contiguous interval touched by every legal vector.
        sums = np.pad(support.cumsum(axis=1), ((0,0),(1,0)))
        interval = (0,16)
        for width in range(1,17):
            options = ((sums[:,width:] - sums[:,:-width]) > 0).all(axis=0)
            if options.any():
                lo = int(np.flatnonzero(options)[0])
                interval = (lo, lo+width)
                break
        differences = unit-unit[:1]
        # Orthogonal projection onto the complement of all possible shape differences.
        _, directions = np.linalg.eigh(differences.T @ differences)
        constrained = np.max(abs(differences @ directions),axis=0) < 1e-7
        affine = directions[:,constrained] @ (directions[:,constrained].T @ unit[0])
        affine[np.abs(affine)<1e-7] = 0.
        assert np.max(abs(unit@affine - affine@affine)) < 1e-6
        return dict(profile=energy, possible=possible, required=required,
                    shared_pulses=(shared*vec[0]).astype(np.int8), affine_unit=affine,
                    first_bounds=(first.min(),first.max()), occupied_interval=interval)

    def extract(self, words, known):
        initial = read(words,known)
        rows, start = initial['row'], initial['start']
        ranks = [None] * len(rows)
        for layout in (74,98):
            selected = np.flatnonzero(start == layout)
            restricted = candidates(words[rows[selected]],known[rows[selected]],layout)
            for j, allowed in zip(selected,restricted,strict=True):
                ranks[j] = np.asarray(allowed,dtype='<i2')
        kv = np.where(start==74,3,2).astype(np.int8)
        all_fields = dict(profile=np.zeros((len(rows),16)), possible=np.zeros((len(rows),16),bool),
                          required=np.zeros((len(rows),16),bool), shared_pulses=np.zeros((len(rows),16),np.int8),
                          affine_unit=np.zeros((len(rows),16)), first_bounds=np.zeros((len(rows),2),np.int8),
                          occupied_interval=np.zeros((len(rows),2),np.int8))
        for i, (k, allowed) in enumerate(zip(kv,ranks,strict=True)):
            assert len(allowed)>0 and (allowed[1:]>allowed[:-1]).all()
            for key, value in self.summarize(int(k),allowed.tobytes()).items():
                all_fields[key][i] = value
        return dict(row=rows, k=kv, rank_count=np.array([len(q) for q in ranks],np.int16), **all_fields),ranks


def summarize(f):
    width = np.diff(f['occupied_interval'],axis=1).ravel()
    return dict(layout=len(f['k']), three_pulse_words=int((f['k']==3).sum()),
                nonuniform=int((np.ptp(f['profile'],axis=1)>1e-7).sum()),
                words_with_excluded_bins=int((~f['possible']).any(axis=1).sum()),
                total_excluded_bins=int((~f['possible']).sum()),
                required_exact_bin_words=int(f['required'].any(axis=1).sum()),
                shared_nonzero_words=int(f['shared_pulses'].any(axis=1).sum()),
                affine_nonzero_words=int(f['affine_unit'].any(axis=1).sum()),
                range_of_admissible_rank_counts=[int(f['rank_count'].min()),int(f['rank_count'].max())] if len(width) else [],
                shortest_proven_occupied_widths={str(a):int(b) for a,b in zip(*np.unique(width,return_counts=True))})


def freeze():
    assert digest(HERE/'protocol.md') == PROTOCOL
    reader = Reader()
    records = {}
    for name, folder in STREAMS.items():
        report = json.loads((folder/'report.json').read_bytes())
        slot = report.get('diversity',{}).get('direct_slots') or report['direct_slots']
        archive = folder / slot['file']
        with np.load(archive) as z:
            words, known = z['direct_octets'],z['direct_octet_mask']
            coords = (20*z['ticks'].astype(np.int64)[:,None] + np.arange(20)).ravel()
        fields,_ = reader.extract(words.reshape(-1,33),known.reshape(-1,33))
        native = coords[fields.pop('row')]
        path = OUT/(name+'.npz')
        np.savez_compressed(path,native=native,**fields)
        records[name] = dict(projection=digest(archive), output_sha256=digest(path),
                             native_origin=int(coords[0]), **summarize(fields))
    return dict(protocol_sha256=PROTOCOL, reader_sha256=digest(HERE/'fields.py'),
                candidate_sha256=digest(HERE/'range/ranks.py'), tables_sha256=digest(OUT/'stock.i8'),
                layout_sha256=digest(HERE/'layout.c'), sources=records)


if __name__ == '__main__':
    seal = freeze()
    (HERE/'sealed.json').write_text(json.dumps(seal,indent=2,sort_keys=True)+'\n')
