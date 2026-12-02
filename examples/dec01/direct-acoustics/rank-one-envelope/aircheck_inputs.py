"""Project the sealed historical-aircheck RF inventory onto the waveform study's sources."""
import argparse
from pathlib import Path

import envelope as h

SECOND='420b3fda6cf9430461a75415f56e000b2ed074a2dda128907ad55816afa301b9'


def run(pin):
    archive=h.read(h.check(h.WORK/'aircheck/sealed.json',pin))
    h.check(h.HERE/'aircheck/second-protocol.md',SECOND)
    if (archive['protocol_sha256']!=SECOND or set(archive['admitted'])!=set(archive['sources'])
            or archive['initial_admitted']!=[] or not archive['admitted']):
        raise ValueError('Unrecognized source qualification or absent historical speech')
    out={}
    for n,entry in archive['sources'].items():
        if entry['missing_words'] or entry['recovered_observed_octets']!=22*entry['words']:
            raise ValueError('Incomplete observed-word aircheck reception')
        out[n]={}
        for k,file in [('protected','protected.wav'),('words','words.npy'),('stock','stock.pcm')]:
            row=entry['files'][file]
            # The source preparation verified its independent decoded stock receipt.
            # The prediction process gets only the source-side data.
            if k!='stock':
                h.check(h.ROOT/row['path'],row['sha256'])
            out[n][k]=row
    h.save(h.WORK/'aircheck-inputs.json',dict(archive_sha256=pin,admitted=out))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive_seal_sha256')
    run(p.parse_args().archive_seal_sha256)
