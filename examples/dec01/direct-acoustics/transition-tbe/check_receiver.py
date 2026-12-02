"""Compare normal receiver transition TBE archives with independent scalar and stock evidence."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import numpy as np

from fields import MODE_CLASSES, WIDTHS, consistent_bits, domains
from verify import DIRECT, FIELD, HERE, ROOT, WORK, checked, digest, load_projection, sources
from received_transition_tbe import FIELD_NAMES, transition_tbe


def verify_domains(words, mask, actual, bitmask, value, truths=None):
    exact = 0
    for i, word in enumerate(words):
        independent = domains(word, mask[i])
        for j, field in enumerate(FIELD_NAMES):
            width = WIDTHS[field]
            domain = independent[field]
            saved = int(actual[i,j])
            expect = 0 if domain.bit_count() == (1 << width) else domain
            bits, known = consistent_bits(domain,width)
            if (saved,int(bitmask[i,j]),int(value[i,j])) != (expect,known,bits):
                raise ValueError('Optimized bit evidence differs from independent scalar enumeration')
            if truths is not None:
                t = truths[i][field]
                if (not (domain & 1<<t)) or t & known != bits:
                    raise ValueError('A certified bit disagreed with the instrumented 3GPP decoder')
            exact += int(domain.bit_count()==1)
    return exact


def check_stock():
    output = {}
    for name, (_,projection,_) in sources().items():
        words = load_projection(projection)
        mask = np.broadcast_to(DIRECT,words.shape)
        indices,sets,bits,vals = transition_tbe(words,mask)
        rows = {}
        with (WORK/(name+'.tsv')).open() as path:
            for row in csv.DictReader(path,delimiter='\t'):
                if int(row['tc']) != -1:
                    rows[int(row['row'])] = {f:int(row[f]) for f in FIELD_NAMES}
        if set(rows) != set(indices):
            raise ValueError('A transition stock row was missing')
        exact = verify_domains(words[indices],mask[indices],sets,bits,vals,[rows[i] for i in indices])
        output[name] = dict(transition_words=len(indices), all_field_domains_checked=int(sets.size),
                            exact_indices=exact, consensus_bits=int(np.unpackbits(bits).sum()))
    return output


def check_radio(name, reference):
    base=WORK/'replays'/name
    report=json.loads((base/'report.json').read_bytes())
    entry=report['direct_transition_tbe']
    target=base/entry['file']
    source=base/report['direct_slots']['file']
    with np.load(source,allow_pickle=False) as projected:
        ticks, words, mask = (projected[k] for k in ('ticks','direct_octets','direct_octet_mask'))
    valid_rows,slots=np.nonzero(mask[:,:,0]&np.isin(words[:,:,0],list(MODE_CLASSES)))
    with np.load(target,allow_pickle=False) as z:
        np.testing.assert_array_equal(z['ticks'],ticks[valid_rows])
        np.testing.assert_array_equal(z['slots'],slots)
        np.testing.assert_array_equal(z['mode_octets'],words[valid_rows,slots,0])
        np.testing.assert_array_equal(z['field_names'],FIELD_NAMES)
        if len(slots) != entry['observed_transition_words']:
            raise ValueError('Lost eligible rows')
        exact=verify_domains(words[valid_rows,slots],mask[valid_rows,slots],z['index_domains'],z['known_bit_masks'],z['known_bit_values'])
        histogram=Counter(map(int,z['mode_octets']))
    shared={}
    for f in ('packets.npz','direct-slots.npz','direct-transition-glottal.npz','direct-transition-innovation.npz'):
        path=FIELD/reference/'transport'/f
        if path.exists():
            old=digest(path)
            checked(base/'transport'/f,old)
            shared[f]=old
    return dict(source_format=report['source_format'],iq_sha256=digest(Path(report['source'])),
                consumed_sample_pairs=report['consumed_sample_pairs'],crc_valid_packets=report['crc_valid_packets'],
                archive_sha256=digest(target),earlier_output_bytes_unchanged=shared,
                modes={hex(k):v for k,v in sorted(histogram.items())},
                stock_layout_independent_exact_indices=exact,
                **{k:v for k,v in entry.items() if k not in ('file','layout','coordinates')})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=HERE/'receiver.json')
    args=parser.parse_args()
    observations=check_stock()
    references={'3205':'receiver/3205-primary','6140':'receiver/6140-primary','nov28-cf32':'cf32-entry/final-6140'}
    radio={name:check_radio(name,origin) for name,origin in references.items()}
    result=dict(receiver_sha256=digest(ROOT/'scripts/receive_drm_iq.py'),
                exporter_sha256=digest(ROOT/'scripts/received_transition_tbe.py'),
                test_sha256=digest(ROOT/'scripts/test_received_transition_tbe.py'),
                stock_receipt_sha256=digest(HERE/'stock.json'),independent_synthetic_tests=4,
                authored_sources=observations, broadcasts=radio)
    with args.output.open('x') as f:
        json.dump(result,f,indent=2);f.write('\n')


if __name__ == '__main__':
    main()
