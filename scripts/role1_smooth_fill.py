"""Choose role-1 substitute bytes for smoothness, then check it on genuine speech.

The pilot showed the true role-1 bytes are not identifiable: every value passes the decoder and
continuity does not favour the truth. So this script does not recover keys. Per group, it picks
the six substitute bytes that minimise log-mel discontinuity around the role-1 frames. It is
aimed at the audible frame-rate stutter.

The legitimacy check runs on genuine encoded speech, where the truth is known. It asks whether
smoothing also improves intelligibility (STOI and eSTOI) compared with the confirmed role1_donor
fill, or is only smoother. Four excerpts choose and four confirm.

README.md, section "Audio evidence and limitations", says the original role-1 continuity pilot
inserted a constant plaintext byte across different frames. It reports the corrected --pilot of
role1_key_search.py: the true mask ranked first at four of six individually hidden positions,
with the other five bytes supplied in each trial. Every candidate passed the decoder's flag
checks. This corrected result differs from the pilot result in the first paragraph.

smooth_fill() works on one 60-frame group. It sets the six unknown role-1 bytes (frame bytes 16,
19, 22, 25, 28 and 31) to 0, then takes the positions in that order. For each position it tries
all 256 values, with one value in all 15 role-1 frames. It keeps the value with the fewest
flagged role-1 frames, then the lowest roughness, both measured as in role1_key_search.py.
Role-0 and role-1 frames are supplied, and roles 2 and 3 are erased. It returns the frames, a
boolean array that is true for the supplied frames, and the chosen byte per position.

main() builds the traced decoder with role1_key_search.build_traced. Excerpt i starts at
160 + 85 * i seconds. For each excerpt the unmasked frames are decoded as the truth. erase_all
and role1_donor (from partial_frame_quality.apply_strategy) and role1_smooth are then scored by
STOI and eSTOI against the truth. The first --select excerpts are the select set, and the rest
are the holdout set. role1_smooth beats role1_donor on the holdout set when its mean eSTOI is
higher and its mean STOI is not lower. The random generator is numpy default_rng with seed 5150.
No fill in this script draws from it.

Caveat: as committed, main() calls role1_key_search.genuine_group with three arguments (tmp,
offset, log), and that function takes four (tmp, offset, reference, log). smooth_fill() calls
role1_key_search.decode_batch, and role1_key_search.py defines no function of that name. So
main() stops with a TypeError at the first excerpt, after the traced build and before
report.json and calls.json are written.

Inputs:
--out DIR is required. It is resolved against the repository root and must not exist yet.
--select N is the number of excerpts used to choose. The default is 4.
--holdout N is the number of further excerpts used to confirm. The default is 4.
The script loads build_evs_gcc_independent.py, role1_key_search.py and partial_frame_quality.py
from its own folder. The excerpts come from role1_key_search.genuine_group, which cuts a
reference audio file with ffmpeg and encodes it with work/evs_gcc_independent/EVS_cod.
partial_frame_quality.decode runs work/evs_gcc_independent/EVS_dec at 16 kHz. When
work/evs_gcc_independent/EVS_dec_traced does not exist, role1_key_search.build_traced compiles
it with gcc from the EVS source in work/ref/evs/src/c-code. The script needs NumPy, and pystoi
for scoring.

Outputs:
The script creates DIR and a temporary smooth_* directory inside it, deleted at the end. A
traced build writes work/evs_gcc_independent/EVS_dec_traced and
work/evs_gcc_independent/traced_build/ (decoder_traced.c and traced.rsp). The build runs before
the TypeError of the caveat. The script prints one JSON line per excerpt: excerpt, role (select
or holdout), scores (stoi and estoi per fill), and chosen_bytes. It writes DIR/report.json with the
summary and the rows, and DIR/calls.json with the logged tool calls. The summary has the select
and holdout means of STOI and eSTOI for erase_all, role1_donor and role1_smooth,
smooth_beats_donor_on_holdout and a note. The summary is printed last.

Used by:
examples/dec01/a3s-fill/design_review.json lists this script among the files read and notes
that it has no mode logic. examples/dec01/a3s-fill/protocol.md does not name this script. Its
section "2. Background" describes role1_smooth, the default role-1 fill of
scripts/kcbs_decode_audio.py, which imports smooth_fill from this script. That study does not
compare role1_smooth.
scripts/render_window_best.py and scripts/kcbs_decode_audio.py import smooth_fill.
requirements.txt pins pystoi==0.4.1 as an optional dependency for scoring in this script.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from build_evs_gcc_independent import linux
import role1_key_search as rks

_spec = importlib.util.spec_from_file_location('pfq', HERE/'partial_frame_quality.py')
pfq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pfq)

RATE = 16000
POSITIONS = rks.ROLE1_UNKNOWN


def smooth_fill(tmp, label, frames, log, rng):
    """Greedy, bit-order choice of the six role-1 bytes minimising roughness."""
    span = len(frames)
    slot = np.arange(span) % 4
    role1 = np.flatnonzero(slot == 1)
    keep = np.isin(slot, (0, 1))
    current = frames.copy()
    current[np.ix_(role1, POSITIONS)] = 0
    chosen = {}
    for position in POSITIONS:
        batch = np.repeat(current[None, :, :], 256, axis=0)
        batch[:, role1, position] = np.arange(256, dtype=np.uint8)[:, None]
        flags, pcm = rks.decode_batch(tmp, label + '_p' + str(position),
                                      batch.reshape(-1, 33), np.tile(keep, 256), log)
        rough = rks.roughness(pcm, span, role1)
        flagged = np.array([int((flags[s*span:(s+1)*span][role1] != 0).any(axis=1).sum())
                            for s in range(256)])
        best = int(np.lexsort((rough, flagged))[0])
        current[np.ix_(role1, [position])] = best
        chosen[int(position)] = best
    return current, keep, chosen


def _stoi(*args, **kwargs):
    from pystoi import stoi          # imported on use: only scoring needs it
    return stoi(*args, **kwargs)


def quality(truth, test):
    n = min(len(truth), len(test))
    a = truth[:n].astype(float)/32768
    b = test[:n].astype(float)/32768
    return dict(stoi=round(float(_stoi(a, b, RATE)), 4),
                estoi=round(float(_stoi(a, b, RATE, extended=True)), 4))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', required=True)
    ap.add_argument('--select', type=int, default=4)
    ap.add_argument('--holdout', type=int, default=4)
    a = ap.parse_args()
    out = (ROOT/a.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    log, rows = [], []
    rng = np.random.default_rng(5150)
    rks.build_traced(log)
    with tempfile.TemporaryDirectory(prefix='smooth_', dir=out) as td:
        tmp = Path(td)
        for i in range(a.select + a.holdout):
            offset = 160 + i*85
            frames = rks.genuine_group(tmp, offset, log)
            span = len(frames)
            truth = pfq.decode(tmp, 'truth' + str(i), frames, np.ones(span, bool), log)
            row = dict(excerpt='ref_' + str(offset) + 's',
                       role='select' if i < a.select else 'holdout', scores={})
            for name in ('erase_all', 'role1_donor'):
                built, keep = pfq.apply_strategy(frames, name, rng, frames)
                row['scores'][name] = quality(truth, pfq.decode(tmp, 'c%d_%s' % (i, name),
                                                                built, keep, log))
            built, keep, chosen = smooth_fill(tmp, 'sm%d' % i, frames, log, rng)
            row['scores']['role1_smooth'] = quality(truth, pfq.decode(tmp, 'c%d_smooth' % i,
                                                                      built, keep, log))
            row['chosen_bytes'] = chosen
            rows.append(row)
            print(json.dumps(row), flush=True)

    def mean(group, name, metric):
        return float(np.mean([r['scores'][name][metric] for r in rows if r['role'] == group]))

    summary = {name: dict(select_stoi=round(mean('select', name, 'stoi'), 4),
                          select_estoi=round(mean('select', name, 'estoi'), 4),
                          holdout_stoi=round(mean('holdout', name, 'stoi'), 4),
                          holdout_estoi=round(mean('holdout', name, 'estoi'), 4))
               for name in ('erase_all', 'role1_donor', 'role1_smooth')}
    better = (summary['role1_smooth']['holdout_estoi'] > summary['role1_donor']['holdout_estoi'] and
              summary['role1_smooth']['holdout_stoi'] >= summary['role1_donor']['holdout_stoi'])
    summary['smooth_beats_donor_on_holdout'] = bool(better)
    summary['note'] = ('Smoothing does not recover keys. If it does not beat role1_donor on '
                       'intelligibility it may still reduce stutter, which is a listening choice.')
    (out/'report.json').write_text(json.dumps(dict(summary=summary, rows=rows), indent=2),
                                   encoding='utf-8')
    (out/'calls.json').write_text(json.dumps(log, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == '__main__':
    main()
