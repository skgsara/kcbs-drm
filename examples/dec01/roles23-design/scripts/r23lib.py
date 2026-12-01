"""Roles 2-3 design note: shared helpers for the EXPLORATORY feasibility checks.

Exploratory only.  Nothing here is a registered measurement.  It reads only the ten spent round-2 syn-dev
sources (the POOLS of examples/dec01/a3t-v2/scripts/pipelib.py), opened by explicit path, and the TCX20
probe API in work/a3h/tcx20/probe/tcxprobe.py (read-only).  It writes only under this track's
results/exploratory_* (see out_path()).  It never opens DEV/TEST captures, key files or sealed data.

Group geometry (KCBS): 60 frames per group, frame f has role f % 4 and cycle f // 4.  Masked byte j of a
frame is payload byte 3j = frame byte 1 + 3j = frame bits 8+24j .. 15+24j (j = 0..10).  Role r's masked
bytes are ks[11r + j]; role 3's j10 would be ks[43] and is clear.  Role 0 and role-1 j0..j4 are
text-known (ks[0..15]); roles 2-3 have no text-known byte.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TRACK = HERE.parent
ROOT = TRACK.parents[2]
RESULTS = TRACK/'results'
PROBE_DIR = ROOT/'work/a3h/tcx20/probe'
sys.dont_write_bytecode = True
sys.path.insert(0, str(PROBE_DIR))
from tcxprobe import (TcxProbe, is_tcx20, canonical, determined, smooth3, cosine,  # noqa: E402
                      MARKS, VALS)

# The ten spent round-2 sources (pipelib.POOLS), by explicit path.  Every role in them is development data.
SPENT = {
    'nov27-programme': 'work/phase1/streams/eval/nov27-programme.npz',
    'wangjaesan-02-seashore': 'work/phase1/streams/eval/wangjaesan-02-seashore.npz',
    'librosa-vibeace': 'work/phase1/streams/eval/librosa-vibeace.npz',
    'librosa-brahms': 'work/phase1/streams/eval/librosa-brahms.npz',
    'librosa-fishin': 'work/phase1/streams/eval/librosa-fishin.npz',
    'wjs-01-happy-country': 'work/phase1/streams/prior/wjs-01-happy-country.npz',
    'wjs-04-merry-laughter': 'work/phase1/streams/prior/wjs-04-merry-laughter.npz',
    'wjs-07-wellside': 'work/phase1/streams/prior/wjs-07-wellside.npz',
    'wjs-10-return-voyage': 'work/phase1/streams/prior/wjs-10-return-voyage.npz',
    'wjs-13-cuckoos': 'work/phase1/streams/prior/wjs-13-cuckoos.npz',
}
NC = 320                     # lines scored, as in round 1/2
NL_FULL = 800                # all probe lines (compact record), for the bit-visibility check
MI = {m: i for i, m in enumerate(MARKS)}
VI = {v: i for i, v in enumerate(VALS)}


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def out_path(name):
    """Only results/exploratory_* inside this track may be written."""
    if not name.startswith('exploratory_') or '/' in name or '..' in name:
        raise SystemExit('refusing to write %r: outputs go to results/exploratory_* only' % name)
    RESULTS.mkdir(exist_ok=True)
    return RESULTS/name


def jdump(obj, name):
    def d(o):
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, (set, tuple)):
            return list(o)
        return str(o)
    p = out_path(name)
    tmp = p.with_name(p.name + '.tmp')
    tmp.write_text(json.dumps(obj, indent=1, default=d))
    tmp.replace(p)                       # atomic: never leave a half-written result
    return p


def load_flat(name):
    """(N, 33) uint8 frames of a spent source, truncated to whole groups; and its input record."""
    if name not in SPENT:
        raise SystemExit('refusing source %r: only the ten spent round-2 sources are allowed' % name)
    p = ROOT/SPENT[name]
    fr = np.load(p)['frames'].astype(np.uint8)
    fr = fr[:len(fr)//60*60]
    return fr, {SPENT[name]: sha256(p)}


def core_class(mode_bytes):
    """0 = ACELP-family (anything that is not an MDCT-switching frame), 1 = TCX20 (0xFC-0xFF),
    3 = HQ (0xF8-0xFB).  The mode byte is clear on air."""
    b = np.asarray(mode_bytes).astype(np.int64)
    out = np.zeros(b.shape, np.int8)
    out[(b & 0xFC) == 0xFC] = 1
    out[(b & 0xFC) == 0xF8] = 3
    return out


def bit_at(frames, pos):
    """Frame bit at position pos (per row), MSB-first; pos may be an array."""
    frames = np.asarray(frames, np.uint8)
    pos = np.asarray(pos, np.int64)
    byte = np.take_along_axis(frames, (pos//8)[..., None].clip(0, 32), -1)[..., 0]
    return (byte >> (7 - pos % 8)) & 1


def masked_byte_of_bit(pos):
    """Masked byte index j (0..10) holding frame bit pos, or -1 if the bit is in a clear byte."""
    pos = np.asarray(pos, np.int64)
    k = (pos - 8)
    j = k // 24
    inside = (k >= 0) & (k % 24 < 8) & (j <= 10)
    return np.where(inside, j, -1)


def det_score(rc, ref, j, role3):
    """Round 1/2 det score: mean over scored frames of cos(smooth3(|x|*D), smooth3(|ref|*D)), D = lines
    determined by bytes <= j; a decode with a BER exit forced by bytes <= j scores -2.  rc: (n, S).
    For role 3, j10 is clear on air, so it counts as known in both D and the forced-BER test (design
    review nit: before 2026-12-01 03:40 the forced-BER test treated role 3's j10 as unknown)."""
    lvl = j + 1
    x = np.abs(rc['x'].astype(np.float64))
    D = determined(rc, lvl, role3=role3)
    known_mask = (1 << lvl) - 1
    if role3:
        known_mask |= 1 << 10                # role 3's j10 = ks[43] is clear (as in determined(role3=True))
    forced = (rc['kind'] != 1) & (((rc['ber_prm'] != 0) & (rc['ac_ber_code'] == 0)) |
                                  ((rc['ac_ber_code'] > 0) &
                                   ((rc['ac_ber_dep'].astype(int) & ~known_mask & 0x7FF) == 0)))
    valid = ~forced.any(1)
    s = cosine(smooth3(x*D), smooth3(ref[None]*D)).mean(1)
    return np.where(valid, s, -2.0)
