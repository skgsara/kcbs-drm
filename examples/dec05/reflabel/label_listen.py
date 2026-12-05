#!/usr/bin/env python3
"""Render a keyed timeline with reference-label LSF keys in place of v3's (descriptive oracle on
development data; the labels come from the stream reference, so this is NOT an IQ-only receiver).

    python label_listen.py KEYED_DIR V3_DIR LABELS.npz OUT_DIR

Reuses the frozen v3 run's solver outputs (joint.npz, pitch.npy, gain.npy) and its stream assembly
(syn_listen.stream, policy solver_p_g). Writes:
  lab_p_g.wav     roles 2-3 LSF keys: the standard-tier label where one exists, else v3's key if v3's
                  gate (conf >= 0.7) accepts it; pitch and gain keys as v3
  v3_p_g.wav      v3's own gated picks everywhere (should equal v3's solver_p_g.wav: a check)
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
D3 = ROOT/'examples/dec03'
sys.path.insert(0, str(ROOT/'scripts'))
sys.path.insert(0, str(D3/'syn'))
sys.path.insert(0, str(D3/'live'))
sys.path.insert(0, str(HERE))
from group_key_audit import write_g192  # noqa: E402
from keyed_listen import decode, is_acelp, keyed_timeline, load_transport  # noqa: E402
from syn_listen import stream  # noqa: E402
from hidden_listen import DECODER, live_groups  # noqa: E402
from summarise import accept  # noqa: E402


def main():
    kd, v3, labp, out = (Path(x) for x in sys.argv[1:5])
    out.mkdir(parents=True, exist_ok=True)
    rep = json.loads((kd/'report.json').read_text())
    transport = Path(rep['transport'])
    if not transport.is_absolute():
        transport = ROOT/transport
    counters, du, present = load_transport(transport)
    with np.load(kd/'keys.npz') as z:
        ks16, accepted = z['ks'], z['accepted']
    first, frames0, keep0, kind = keyed_timeline(counters, du, present, ks16, accepted, 'fill')
    sel, plain, cipher, ks = live_groups(counters, du, present, ks16, accepted)
    gid_of = {int(counters[g]): i for i, g in enumerate(sel)}
    J = np.load(v3/'joint.npz')
    keys = {(int(J['gid'][i]), int(J['role'][i])): (int(J['k0'][i]), int(J['k1'][i]), bool(J['conf'][i] >= 0.7))
            for i in range(len(J['gid']))}
    pitch = {(int(r[0]), int(r[1])): int(r[2]) for r in np.load(v3/'pitch.npy')}
    gain = {(int(r[0]), int(r[1])): int(r[2]) for r in np.load(v3/'gain.npy')}
    z = dict(np.load(labp))
    acc = accept(z)
    lab = {}
    for i in range(len(z['counter'])):
        if z['val'][i]:
            continue
        g = gid_of.get(int(z['counter'][i]))
        if g is None:
            continue
        lab[(g, int(z['role'][i]))] = (int(z['k0'][i]), int(z['k1'][i]), bool(acc[i]))
    keys_lab = dict(keys)
    n_lab = 0
    for k, v in lab.items():
        if v[2]:
            keys_lab[k] = (v[0], v[1], True)
            n_lab += 1
    report = dict(keyed=str(kd), v3=str(v3), labels=str(labp), labelled_roles=n_lab, policies={})
    for name, K in (('v3_p_g', keys), ('lab_p_g', keys_lab)):
        f, good = stream(plain, 'solver_p_g', K, cipher, pitch, gain)
        f, good = f.reshape(len(sel), 60, 33), good.reshape(len(sel), 60)
        frames, keep = frames0.copy(), keep0.copy()
        for i, g in enumerate(sel):
            base = (int(counters[g]) - first)*60
            gd = good[i].copy()
            gd[(np.arange(60) % 4 == 1) & ~is_acelp(f[i, :, 0])] = False
            frames[base:base+60] = f[i]
            keep[base:base+60] = gd
        path = out/f'{name}.192'
        write_g192(path, frames, keep)
        pcm = decode(path, out/f'{name}.wav', 32, DECODER)
        report['policies'][name] = dict(stream_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                        pcm_sha256=hashlib.sha256(pcm.tobytes()).hexdigest())
    (out/'report.json').write_text(json.dumps(report, indent=1) + '\n')
    print(json.dumps(report, indent=1))


if __name__ == '__main__':
    main()
