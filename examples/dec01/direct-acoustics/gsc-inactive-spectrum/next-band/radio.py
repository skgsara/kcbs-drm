"""Export second-band constraints on the original word clock from one KCBS IQ recording."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from fields import Reader, summarize
from stock import ROOT, digest


def run(iq, out, dream, rate):
    # This builds universal EVS geometry. It consumes no signal or training corpus.
    reader = Reader()
    out.mkdir(parents=True,exist_ok=False)
    native = out/'received'
    command = [sys.executable,'-B',ROOT/'scripts/receive_drm_iq.py',iq,native,'--dream',dream]
    if rate is not None:
        command += ['--sample-rate',str(rate)]
    with (out/'receiver.log').open('wb') as log:
        subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
    report = json.loads((native/'report.json').read_bytes())
    slot = report.get('diversity',{}).get('direct_slots') or report['direct_slots']
    src = native/slot['file']
    with np.load(src,allow_pickle=False) as z:
        words,known,ticks = z['direct_octets'],z['direct_octet_mask'],z['ticks']
    if words.shape != (len(ticks),20,33) or words.shape != known.shape:
        raise ValueError('unexpected direct projection dimensions')
    fields,_ = reader.extract(words.reshape(-1,33),known.reshape(-1,33))
    rows = fields.pop('row')
    native_words = 20*ticks[rows//20].astype(np.int64) + rows%20
    archive = out/'second-band.npz'
    np.savez_compressed(archive,native=native_words,**fields)
    receipt = dict(source_sha256=digest(iq), complex_pairs=report['consumed_sample_pairs'],
                   complete_audio_words=report['audio']['supplied_words'],
                   projection_sha256=digest(src), file=archive.name, archive_sha256=digest(archive),
                   native_origin=int(20*int(ticks[0])) if len(ticks) else None, **summarize(fields))
    (out/'report.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iq',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--sample-rate',type=int)
    parser.add_argument('--dream',type=Path,default=ROOT/'work/dream-clear-control/dream')
    args = parser.parse_args()
    run(args.iq.resolve(),args.output.resolve(),args.dream.resolve(),args.sample_rate)
