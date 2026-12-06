#!/usr/bin/env python3
"""Decode KCBS-2 audio from one IQ recording with per-group text-tail keys.

    python scripts/keyed_listen.py recording.wav work/keyed-out [--sample-rate N] [--offset-hz F]
    python scripts/keyed_listen.py --transport work/rx/transport work/keyed-out
    python scripts/keyed_listen.py --transport work/rxA/transport --transport work/rxB/transport work/keyed-out

Steps, all from the one recording:
  1. the whole-file receiver (receive_drm_iq.py) demodulates the IQ into CRC-checked data units,
     unless --transport points at an existing receiver output. Given two or more times, --transport
     merges the receivers' data units (group_store.GroupStore: the first copy of a (counter, phase)
     wins within a receiver; a unit that two receivers hold with different bytes is dropped) into
     OUT/merged-transport/ (data_units.npz and merge.json) and decodes that; report.json then records
     the merge under 'merge' and its 'transport' is the merged directory. One --transport: no merge,
     no extra file. A recording argument is ignored when --transport is given (a warning on stderr
     names it: 'keyed_listen.py --transport A B OUT' decodes A only; B needs its own --transport);
  2. group_text_keys.py recovers ks[0..15] for each group from its own text tails, with the frozen
     acceptance rule (role-0 EVS audit and margin);
  3. every 20 ms slot of the received timeline is written to one ITU-T G.192 stream:
       role 0 of an accepted group      the exact 33-octet EVS word;
       role 1 of an accepted group      ACELP (mode byte 0x50-0x9f): bytes j = 0..4 exact, and the six
                                        unknown bytes copied from the preceding role-0 word (--role1
                                        fill, the A1 'best no-hidden-byte' policy); transform words
                                        are erased because a wrong byte costs more than concealment;
       roles 2 and 3                    erased (decoder concealment);
       unaccepted or missing groups     erased;
  4. the stock TS 26.443 decoder renders the stream at 32 kHz with full history.

Only role-0 words are exact. report.json counts each class. Nothing here recovers the 27 mask
bytes per group that the text never carries.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import KEYED, MODE_POSITIONS, PACKET_STARTS, write_g192  # noqa: E402
from group_store import GroupStore  # noqa: E402
from group_text_keys import TextModel, solve_and_audit  # noqa: E402

MODEL = ROOT/'models/kcbs-text-keys-v1.npz'
DECODER = ROOT/'work/evs_gcc_independent/EVS_dec'


def is_acelp(mode):
    """Mode byte -> ACELP core, from exact role-0 words: 0x50-0x9b ACELP, 0xf8-0xfa HQ, 0xfc-0xff TCX20."""
    mode = np.asarray(mode)
    return (mode >= 0x50) & (mode < 0xa0)


def load_transport(transport):
    """Counters (N,), du (N, 3, 716) and present (N, 3) from a receiver transport directory."""
    transport = Path(transport)
    z = np.load(transport/'data_units.npz')
    seen = {}
    for c, p, d in zip(z['counters'].astype(np.int64), z['phases'], z['du']):
        seen.setdefault((int(c), int(p)), d)
    counters = sorted({c for c, _ in seen})
    du = np.zeros((len(counters), 3, 716), np.uint8)
    present = np.zeros((len(counters), 3), bool)
    for i, c in enumerate(counters):
        for p in range(3):
            if (c, p) in seen:
                du[i, p] = seen[(c, p)]
                present[i, p] = True
    return np.array(counters, np.int64), du, present


def merge_transport_dirs(transports, out):
    """Merge two or more transport directories with GroupStore into out (data_units.npz + merge.json).

    The first copy of a (counter, phase) wins within a receiver; a unit that receivers hold with
    different bytes is dropped from the merge and counted. Returns the merge.json content."""
    return GroupStore.from_transports(transports).write_transport(out)


def words(du_row):
    """Mode bytes (60,) and masked payloads (60, 32) of one group."""
    payload = np.zeros((60, 32), np.uint8)
    modes = np.zeros(60, np.uint8)
    for phase in range(3):
        for j, (begin, mode) in enumerate(zip(PACKET_STARTS, MODE_POSITIONS)):
            payload[phase*20 + j] = du_row[phase, begin:begin+32]
            modes[phase*20 + j] = du_row[phase, mode]
    return modes, payload


def keyed_timeline(counters, du, present, ks, accepted, role1='fill'):
    first, last = int(counters[0]), int(counters[-1])
    n = (last-first+1)*60
    frames = np.zeros((n, 33), np.uint8)
    keep = np.zeros(n, bool)
    kind = np.zeros(n, np.uint8)      # 0 erased/missing, 1 exact role 0, 2 role-1 partial fill, 3 not keyed
    index = {int(c): i for i, c in enumerate(counters)}
    for c in range(first, last+1):
        i = index.get(c)
        base = (c-first)*60
        if i is None:
            continue
        on = np.repeat(present[i], 20)
        if not accepted[i]:
            kind[base:base+60][on] = 3
            continue
        modes, payload = words(du[i])
        k = ks[i]
        plain = payload.copy()
        plain[0::4][:, KEYED] ^= k[:11]
        plain[1::4][:, KEYED[:5]] ^= k[11:16]
        frames[base:base+60, 0] = modes
        frames[base:base+60, 1:] = plain
        for s in range(60):
            if not on[s]:
                continue
            role = s % 4
            if role == 0:
                keep[base+s] = True
                kind[base+s] = 1
            elif role == 1 and role1 == 'fill' and is_acelp(modes[s]) and on[s-1]:
                frames[base+s, 1:][KEYED[5:]] = plain[s-1][KEYED[5:]]
                keep[base+s] = True
                kind[base+s] = 2
            else:
                kind[base+s] = 3
    return first, frames, keep, kind


def decode(stream_path, out_wav, rate_khz, decoder):
    raw = Path(str(out_wav) + '.raw')
    subprocess.run([str(decoder), '-q', str(rate_khz), str(stream_path), str(raw)], check=True,
                   capture_output=True)
    pcm = np.fromfile(raw, '<i2')
    raw.unlink()
    with wave.open(str(out_wav), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate_khz*1000)
        w.writeframes(pcm.tobytes())
    return pcm


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('recording', nargs='?')
    ap.add_argument('out')
    ap.add_argument('--transport', action='append', metavar='DIR',
                    help='existing receive_drm_iq.py transport directory; give it two or more times to merge '
                         "several receivers' transports into OUT/merged-transport (see above)")
    ap.add_argument('--sample-rate', type=float)
    ap.add_argument('--offset-hz', type=float)
    ap.add_argument('--role1', choices=('fill', 'conceal'), default='fill')
    ap.add_argument('--rate', type=int, default=32, choices=(8, 16, 32, 48))
    ap.add_argument('--model', default=str(MODEL))
    ap.add_argument('--decoder', default=str(DECODER))
    a = ap.parse_args()
    if a.transport and a.recording:
        print(f"warning: ignoring the positional argument {a.recording!r}: it is read as a recording, but "
              f"--transport was given, so only the --transport directories are decoded ({', '.join(a.transport)}). "
              f"If {a.recording!r} is a transport directory, put --transport in front of it.", file=sys.stderr)
    if a.transport and len({Path(t).resolve() for t in a.transport}) != len(a.transport):
        ap.error('--transport names the same directory twice')
    for t in a.transport or ():                 # before OUT exists, so a failed run leaves no empty OUT behind
        if not (Path(t)/'data_units.npz').is_file():
            ap.error(f'--transport {t}: no data_units.npz in that directory')
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=False)
    merge = None
    if a.transport and len(a.transport) > 1:
        merged = out/'merged-transport'
        merge = merge_transport_dirs(a.transport, merged)
        transport = merged.resolve()            # absolute: downstream loaders may run from another directory
    elif a.transport:
        transport = Path(a.transport[0])
    else:
        if not a.recording:
            ap.error('give a recording or --transport')
        cmd = [sys.executable, str(ROOT/'scripts/receive_drm_iq.py'), a.recording, str(out/'rx')]
        if a.sample_rate:
            cmd += ['--sample-rate', str(a.sample_rate)]
        if a.offset_hz:
            cmd += ['--offset-hz', str(a.offset_hz)]
        subprocess.run(cmd, check=True)
        transport = out/'rx'/'transport'
    counters, du, present = load_transport(transport)
    if not len(counters):
        raise SystemExit('no KCBS data units received')
    model = TextModel.load(a.model)
    keys = solve_and_audit(counters, du, model, out/'keys.npz', present=present)
    with np.load(out/'keys.npz') as z:
        ks, accepted = z['ks'], z['accepted']
    first, frames, keep, kind = keyed_timeline(counters, du, present, ks, accepted, a.role1)
    stream = out/'keyed.192'
    write_g192(stream, frames, keep)
    pcm = decode(stream, out/'keyed.wav', a.rate, a.decoder)
    counts = {name: int((kind == v).sum()) for v, name in
              ((1, 'exact_role0_words'), (2, 'role1_partial_fill_words'), (3, 'received_unkeyed_or_hidden_role_words'))}
    report = dict(transport=str(transport), first_counter=first, timeline_slots=len(kind),
                  timeline_seconds=len(kind)/50, groups_with_data=len(counters),
                  complete_groups=int(present.all(1).sum()), keys=keys, slots=counts,
                  erased_slots=int((~keep).sum()), role1_policy=a.role1, rate_khz=a.rate,
                  stream_sha256=hashlib.sha256(stream.read_bytes()).hexdigest(),
                  pcm_sha256=hashlib.sha256(pcm.tobytes()).hexdigest(),
                  note='Exact audio only in role-0 words; role-1 fill and concealment are estimates.')
    if merge is not None:
        report['merge'] = merge
    (out/'report.json').write_text(json.dumps(report, indent=1) + '\n')
    print(json.dumps(report, indent=1))


if __name__ == '__main__':
    main()
