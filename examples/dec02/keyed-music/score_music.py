#!/usr/bin/env python3
"""Score keyed_listen.py output on the November 27 music passage against the published programme.

    work/venv311/bin/python examples/dec02/keyed-music/score_music.py OUT.json \
        3205=work/nov27-keyed-3205 6140=work/nov27-keyed-6140

The comparison stream is examples/nov27/programme.192.gz (hash-checked against replay.json): 1,500
frames whose role-0 words in the 5.20-17.20 s passage are text-supported and whose other words
were inferred historically with outside recordings. Two measurements per keyed run:
  1. word agreement: every exact role-0 word the keyed listener emitted is compared octet for octet
     with the programme frame at the same native coordinate (60*counter + 20*phase + 4*cycle + role);
  2. A1's low-band LSD (Hann, 20 ms, 50 Hz to below 8 kHz) over the passage frames
     (reference slots 260..859), with the keyed and reference streams both decoded at 32 kHz by the
     stock decoder, and the result placed on the reference's erasure curve: random extra
     erasure of the programme stream, 3 draws at 0, 2, 5, 10, 25, 50, 75 %, full decoder history.
Also scored: a control stream that keeps only the programme's own role-0 words in the passage
groups the receiver keyed, erasing everything else exactly where the keyed stream does, which
isolates what is lost to hidden roles from what is lost to the key solver.
"""
import csv
from decimal import Decimal
import gzip
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
NOV = ROOT/'examples/nov27'
DECODER = ROOT/'work/evs_gcc_independent/EVS_dec'
START, STOP, HOP, RATE = 260, 860, 640, 32000
PERCENT = (0, 2, 5, 10, 25, 50, 75)
LOST = struct.pack('<HH', 0x6b20, 0)


def parse_g192(data):
    blocks, k = [], 0
    while k < len(data):
        sync, bits = struct.unpack_from('<HH', data, k)
        blocks.append(data[k:k+4+2*bits])
        k += 4 + 2*bits
    return blocks


def word(block):
    """33 octets of a good G.192 frame, None for an erasure."""
    if struct.unpack_from('<H', block)[0] != 0x6b21:
        return None
    soft = np.frombuffer(block[4:], '<u2')
    return np.packbits(soft == 0x81)


def decode(blocks):
    with tempfile.TemporaryDirectory() as tmp:
        s, r = Path(tmp)/'s.192', Path(tmp)/'s.raw'
        s.write_bytes(b''.join(blocks))
        subprocess.run([str(DECODER), '-q', '32', str(s), str(r)], check=True, capture_output=True)
        return np.fromfile(r, '<i2').reshape(-1, HOP)


def lsd(x, ref):
    x, ref = x.astype(np.float32), ref.astype(np.float32)
    active = np.sum(ref**2, axis=1) > HOP*(32768*10**(-60/20))**2
    win = np.hanning(HOP).astype(np.float32)
    db = lambda f: 20*np.log10(np.abs(np.fft.rfft(f[active]*win, axis=1)) + 1)
    err = db(x) - db(ref)
    f = np.fft.rfftfreq(HOP, 1/RATE)
    return float(np.sqrt(np.mean(err[:, (f >= 50) & (f < 8000)]**2, axis=1)).mean()), int(active.sum())


def reference():
    published = json.loads((NOV/'replay.json').read_text())
    exp = published['streams']['programme']
    data = gzip.decompress((NOV/exp['file']).read_bytes())
    if sha256(data).hexdigest() != exp['g192_sha256']:
        raise SystemExit('programme stream mismatch')
    ids = []
    with (NOV/'frames.csv').open() as f:
        for i, row in enumerate(csv.DictReader(f)):
            assert Decimal(row['time_seconds'])*50 == i
            ids.append(60*int(row['counter']) + 20*int(row['phase']) + 4*int(row['cycle']) + int(row['position']) - 1)
    blocks = parse_g192(data)
    assert len(blocks) == len(ids) == 1500 and np.all(np.diff(ids) == 1)
    return np.array(ids), blocks, exp['g192_sha256']


def main():
    out = Path(sys.argv[1])
    runs = dict(a.split('=', 1) for a in sys.argv[2:])
    ids, ref_blocks, ref_sha = reference()
    ref_pcm = decode(ref_blocks)
    good = np.array([word(b) is not None for b in ref_blocks])
    passage = np.arange(START, STOP)
    samples = [np.random.default_rng([20261212, d]).random(len(ref_blocks)) for d in range(3)]
    curve = []
    for p in PERCENT:
        vals = []
        for v in samples:
            blocks = [LOST if (p and g and x < p/100) else b for b, g, x in zip(ref_blocks, good, v)]
            vals.append(lsd(decode(blocks)[passage], ref_pcm[passage])[0])
        curve.append(float(np.mean(vals)))
    result = dict(programme_g192_sha256=ref_sha, passage_reference_slots=[START, STOP-1],
                  passage_coordinates=[int(ids[START]), int(ids[STOP-1])],
                  erasure_curve_lsd_db=dict(zip(map(str, PERCENT), curve)), runs={})

    def place(x):
        return '>75' if x > curve[-1] else float(np.interp(x, curve, PERCENT))

    for name, d in runs.items():
        d = Path(d)
        rep = json.loads((d/'report.json').read_text())
        first = 60*rep['first_counter']
        mine = parse_g192((d/'keyed.192').read_bytes())
        pcm = decode(mine)
        coords = first + np.arange(len(mine))
        # word agreement on every emitted role-0 word that the programme also carries
        pos = {int(c): i for i, c in enumerate(ids)}
        agree = differ = outside = 0
        for k, b in enumerate(mine):
            w = word(b)
            if w is None or coords[k] % 4:
                continue
            i = pos.get(int(coords[k]))
            r = None if i is None else word(ref_blocks[i])
            if r is None:
                outside += 1
            elif np.array_equal(w, r):
                agree += 1
            else:
                differ += 1
        # passage scoring on frames the keyed timeline covers
        k = ids[passage] - first
        covered = (k >= 0) & (k < len(mine))
        sel, kk = passage[covered], k[covered]
        x, n = lsd(pcm[kk], ref_pcm[sel])
        kept = np.array([word(mine[j]) is not None for j in kk])
        # control: the programme's own role-0 words where the keyed stream kept a word, else erased,
        # over the same timeline
        ctrl = []
        for j, c in enumerate(coords):
            i = pos.get(int(c))
            keep = word(mine[j]) is not None and i is not None and c % 4 == 0
            ctrl.append(ref_blocks[i] if keep and good[i] else LOST)
        xc, _ = lsd(decode(ctrl)[kk], ref_pcm[sel])
        result['runs'][name] = dict(
            directory=str(d), keys=rep['keys'], stream_sha256=rep['stream_sha256'],
            role0_words_vs_programme=dict(agree=agree, differ=differ, not_in_programme=outside),
            passage_frames_covered=int(covered.sum()), passage_frames_with_a_kept_word=int(kept.sum()),
            active_frames=n, low_band_lsd_db=x, equivalent_extra_erasure_percent=place(x),
            control_programme_role0_same_slots_lsd_db=xc,
            control_equivalent_extra_erasure_percent=place(xc))
    out.write_text(json.dumps(result, indent=1) + '\n')
    print(json.dumps(result, indent=1))


if __name__ == '__main__':
    main()
