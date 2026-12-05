#!/usr/bin/env python3
"""Content mix from the CLEAR mode bytes of received data units: is this stretch music, and which family?

Needs no key and no codec: every word's mode byte is sent in the clear (all four roles), so any CRC-valid data
unit gives 20 mode bytes.  Classes (as scripts/keyed_listen.is_acelp and examples/dec05/music/census.py):
ACELP 0x50-0x9F, HQ 0xF8-0xFB, TCX20 0xFC-0xFF, everything else 'other' (inactive/idle/unknown).

    work/venv311/bin/python examples/dec05/m1-capture/mode_mix.py TRANSPORT [TRANSPORT ...]
        [--window-s 300] [--json OUT]

Several transports are unioned by (counter, phase) first-wins (a data unit that passed its CRC is the same at
any receiver; merge_transports.py is the checked version).  Windows are placed with the counter clock
T(c) = 1795934381.232 + (c - 44e6)*1.2 s.

Used for (1) choosing a music-heavy hour LIVE during a capture, from the newest recording cell, and (2) the
HQ-share report the M1 protocol (section 6) requires.  The THRESHOLDS below are a proposal in
docs/M1-capture-plan-2026-12-05.md, not frozen values.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'scripts'))
from group_key_audit import MODE_POSITIONS  # noqa: E402

T_REF, C_REF, GROUP_S = 1795934381.232, 44_000_000, 1.2
# Proposal (owner decides): a window is "music" when transform words (HQ + TCX20) are at least this share of the
# received words, and TCX-/HQ-heavy when that family is at least this share of the transform words.
MUSIC_SHARE, FAMILY_SHARE, MIN_WORDS = 0.50, 0.60, 2000
POS = np.array(MODE_POSITIONS)
ROLE = np.arange(20) % 4


def classify(modes):
    m = np.asarray(modes)
    out = np.full(m.shape, 3, np.uint8)            # other
    out[(m >= 0x50) & (m < 0xA0)] = 0              # ACELP
    out[(m >= 0xF8) & (m <= 0xFB)] = 1             # HQ
    out[m >= 0xFC] = 2                             # TCX20
    return out


def load(paths):
    units = {}
    for p in paths:
        z = np.load(Path(p)/'data_units.npz')
        for c, ph, d in zip(z['counters'].astype(np.int64), z['phases'], z['du']):
            units.setdefault((int(c), int(ph)), d)
    return units


def windows(units, window_s):
    per = {}
    for (c, ph), du in units.items():
        w = int((T_REF + (c - C_REF)*GROUP_S) // window_s)
        cls = classify(du[POS])
        row = per.setdefault(w, np.zeros((4, 4), int))        # [role, class]
        for r in range(4):
            row[r] += np.bincount(cls[ROLE == r], minlength=4)
    out = []
    for w in sorted(per):
        tot = per[w].sum(0)
        words = int(tot.sum())
        transform = int(tot[1] + tot[2])
        out.append(dict(
            start_utc=dt.datetime.fromtimestamp(w*window_s, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
            words=words, acelp=int(tot[0]), hq=int(tot[1]), tcx20=int(tot[2]), other=int(tot[3]),
            transform_share=round(transform/words, 3) if words else None,
            tcx_share_of_transform=round(tot[2]/transform, 3) if transform else None,
            hq_share_of_transform=round(tot[1]/transform, 3) if transform else None,
            hidden_music_words=int(per[w][1:, 1:3].sum()),
            label=label(words, transform, int(tot[1]), int(tot[2]))))
    return out


def label(words, transform, hq, tcx):
    if words < MIN_WORDS:
        return 'too-few-words'
    if transform/words < MUSIC_SHARE:
        return 'speech'
    if tcx/transform >= FAMILY_SHARE:
        return 'music-TCX-heavy'
    if hq/transform >= FAMILY_SHARE:
        return 'music-HQ-heavy'
    return 'music-mixed'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('transports', nargs='+')
    ap.add_argument('--window-s', type=int, default=300)
    ap.add_argument('--json')
    a = ap.parse_args()
    units = load(a.transports)
    rows = windows(units, a.window_s)
    print(f"{'start (UTC)':21s}{'words':>7s}{'ACELP':>7s}{'HQ':>6s}{'TCX20':>7s}{'other':>7s}  {'transform':>9s}  label")
    for r in rows:
        ts = '-' if r['transform_share'] is None else f"{r['transform_share']:.2f}"
        print(f"{r['start_utc']:21s}{r['words']:7d}{r['acelp']:7d}{r['hq']:6d}{r['tcx20']:7d}{r['other']:7d}  {ts:>9s}  {r['label']}")
    if a.json:
        Path(a.json).write_text(json.dumps(dict(window_s=a.window_s, thresholds=dict(
            music_share=MUSIC_SHARE, family_share=FAMILY_SHARE, min_words=MIN_WORDS), windows=rows), indent=1) + '\n')


if __name__ == '__main__':
    main()
