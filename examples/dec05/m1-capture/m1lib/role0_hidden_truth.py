"""The role-0-as-hidden truth runner (stage-2 piece X1 (b); plan section 5 row 5, protocol section 6).

Source of the task: ANALYSIS-SPEC 0.6 (b) "the role-0-as-hidden truth runner (plan row 5, protocol 6; the existing development
script examples/dec05/music/ea/freetruth_role0.py, to be frozen on the capture format frozen here)" [PENDING DECISION X1:
owner]; plan section 5: "role-0-as-hidden truth runner: exists on dev (freetruth_role0.py); freeze on this capture's format";
protocol 6: "Truth: role-0-as-hidden at minimum (exact on any fresh capture, no reference needed)".

The protocol defines only that sentence. The method is the development script's (examples/dec05/music/ea/FREETRUTH.md), kept
literally: role 0 of an accepted group is the one hidden class with free truth, because ks[0..10] cover all eleven masked
bytes of a role-0 word, so its exact decode is the truth. The truth stream holds the role-0 words of the accepted groups only
(every other slot erased, as keyed_listen.keyed_timeline gives it with role 1 concealed). Each arm poses the role-0 words as
hidden and is scored against the exact decode over the ACTIVE role-0 frames (truth frame energy above -60 dBFS), per class:

  exact          the control: the stream itself (scores 0 LSD and about -150 dB ESR by construction)
  conceal        every role-0 word erased (the policy of the shipped receiver for a word it cannot key): the decoder never
                 starts, so the output is silence and the figure is the cost of silence
  randomfill_k   masked bytes j > k of every role-0 word XORed with a uniform non-zero value, k = 0..9 (the prefix curve:
                 bytes j0..jk right, the rest wrong)

Scores per class: n active frames, ESR (dB), LSD 50-8000 Hz and 8-16 kHz (dB; per-frame spectral, role-0 words are 80 ms
apart so no contiguous-audio metric exists), and the equivalent i.i.d. erasure (percent of role-0 words, read off a
calibration sweep of 0, 2, 5, 10, 25, 50 and 75 percent random erasure with the same decoder, three draws; inf when the score
is worse than the 75 percent point). Classes are the contract classes of mode_mix.classify (ACELP 0x50-0x9F, HQ 0xF8-0xFB,
TCX20 0xFC-0xFF, other = everything else); the development script's "acelp" is mode < 0xF8, i.e. ACELP plus other
below 0xF8 (the test of this module recombines the two).

Not built: the development script's ea_k arms (erasure-aware TCX20 decode). They need the tcx_ea probe decoder
(work/a3h/tcx20/ea), which is not in the tree, and FREETRUTH.md records the EA arm as killed. The protocol names no arm.

Scope and honesty. REPORT ONLY: no bound, no gate, no exit status depends on a figure. The equivalent-erasure numbers are on
the scale of this pose (roles 1-3 concealed in truth and in every arm; conceal is inf) and are for ordering inside a class,
not stream equivalent erasure (FREETRUTH.md, Mythos reply correction 2). Counts and scores are per run, one run per
capture or frequency-block, never pooled across runs (protocol 6). The truth is exact only as far as the accepted key is
right (an accepted group passed the isolated role-0 audit and margin5 >= 5.0; ROLE1-TRUTH-SPEC reports the CRC witnesses).

Determinism. Random numbers are seeded as the development script seeds them: numpy default_rng([20261205, 1, draw, sum of
the code points of the run name]) per draw; the xor arrays of k = 0..9 are drawn in that order, then the seven erasure
masks, whichever arms are asked for, so a subset of arms reproduces the same draws. The decoder is work/evs_gcc_independent/EVS_dec
(`-q -no_delay_cmp 32`, rendering only, INFO pin of ANALYSIS-SPEC 6.5), its sha256 is recorded in the output.

Cost. One decode takes about 1 s per 60 s of timeline; a full run is 1 truth decode, 30 randomfill decodes and 18 calibration
decodes per capture. A 6 h block is a timeline of 6 h (gaps are erased frames): about 6 min per decode, so use `--arms`,
`--draws` and `--no-calibration` on a registered block, and run it niced and alone.

Inputs: `--dev NAME` reads work/devsets/NAME.npz (counters, du (G,3,716), ks, accepted; every phase present, as the
development script does); `--block OUT --khz K --report report.json` reads one frequency-block of a block output tree with the
consumer-side reader m1lib/interface.py, which refuses valid=false and partial=true frequency-blocks (valid_false, partial) and
the other named refusals; the run is then NOT MEASURED with those reasons, and other blocks go on.

Importing this module has no side effects (the pinned scripts are imported on first use).
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

try:
    from . import _repo
    from .contract import Refusal
except ImportError:                      # run as a script: python3 m1lib/role0_hidden_truth.py ...
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from m1lib import _repo
    from m1lib.contract import Refusal

RATE_HZ = 32000
RATE_KHZ = 32
FRAME = 640                                          # samples per 20 ms frame at 32 kHz
ACTIVE_FLOOR_DBFS = -60.0                            # a truth frame is active above this energy
KEY_COLS = 1 + 3 * np.arange(11)                     # frame columns of the eleven masked bytes of a word (mode byte first)
ERASURE_PERCENT = (0, 2, 5, 10, 25, 50, 75)          # calibration points, percent of role-0 words erased
DRAWS = 3
SEED = 20261205                                      # freetruth_role0.py: default_rng([SEED, 1, draw, sum(map(ord, name))])
SEED_TAG = 1
RANDOMFILL_K = tuple(range(10))
ARMS = ('exact', 'conceal') + tuple('randomfill_%d' % k for k in RANDOMFILL_K)
CLASSES = ('tcx20', 'hq', 'acelp', 'other')          # mode_mix.classify codes 2, 1, 0, 3
CLASS_CODE = {'acelp': 0, 'hq': 1, 'tcx20': 2, 'other': 3}
METRICS = ('esr_db', 'lsd_lo', 'lsd_hi')
DECODER = _repo.ROOT / 'work' / 'evs_gcc_independent' / 'EVS_dec'
DEVSETS = _repo.ROOT / 'work' / 'devsets'
LABEL = 'role-0-as-hidden truth (protocol 6; report only, not a gate)'


# ----------------------------------------------------------------------------------------------------------------
# the stream
# ----------------------------------------------------------------------------------------------------------------
class Stream:
    """The role-0 truth stream of one capture: frames (n, 33) uint8 (mode byte and 32 payload bytes, role-0 words unmasked
    with ks[0..10]), keep (n,) bool (True only for the role-0 words of accepted groups that were received), cls (n,) the
    mode_mix class code of every frame (0 ACELP, 1 HQ, 2 TCX20, 3 other)."""

    def __init__(self, frames, keep, cls, first):
        self.frames, self.keep, self.cls, self.first = frames, keep, cls, first
        self.n = len(frames)
        self.role0 = np.flatnonzero(keep)

    def class_mask(self, name):
        m = np.zeros(self.n, bool)
        m[self.role0] = self.cls[self.role0] == CLASS_CODE[name]
        return m

    def role0_words(self):
        return {c: int((self.cls[self.role0] == CLASS_CODE[c]).sum()) for c in CLASSES}


def _sibling(name):
    """A module of this package, whether this file is imported as m1lib.role0_hidden_truth or run as a script."""
    import importlib
    return importlib.import_module('.' + name, __package__) if __package__ else importlib.import_module('m1lib.' + name)


def _mode_mix():
    """mode_mix.py, imported unchanged through m1lib.clock (never re-implemented)."""
    return _sibling('clock')._mode_mix()


def build_stream(counters, du, present, ks, accepted):
    """The role-0 stream of arrays shaped as keyed_listen.load_transport and the keys give them: counters (G,), du (G, 3, 716),
    present (G, 3), ks (G, 16), accepted (G,). The words are built by the pinned scripts/keyed_listen.keyed_timeline with
    role 1 concealed (imported unchanged), so only the role-0 words of accepted groups are kept."""
    kl = _repo.import_script('keyed_listen')
    first, frames, keep, kind = kl.keyed_timeline(np.asarray(counters), np.asarray(du), np.asarray(present, bool),
                                                  np.asarray(ks), np.asarray(accepted, bool), role1='conceal')
    role0 = (kind == 1) & (np.arange(len(frames)) % 4 == 0)
    if not np.array_equal(role0, keep):
        raise ValueError('keyed_timeline kept a slot that is not a role-0 word of an accepted group')
    cls = _mode_mix().classify(frames[:, 0])
    return Stream(np.ascontiguousarray(frames), np.asarray(keep, bool), np.asarray(cls, np.uint8), int(first))


def arrays_from_block(blk):
    """(counters, du (G,3,716), present (G,3), ks, accepted) of an interface.FrequencyBlock: the padded union of the counters
    of keys and units; a phase is present when its units row is held and in time (the rows ROLE1-TRUTH-SPEC 3.1 uses)."""
    counters = np.asarray(blk.counters, np.int64)
    g = len(counters)
    du = np.zeros((g, 3, 716), np.uint8)
    present = np.zeros((g, 3), bool)
    u = blk.units
    ok = u.held & u.in_time
    idx = np.searchsorted(counters, u.counters[ok])
    du[idx, u.phases[ok].astype(np.int64)] = u.du[ok]
    present[idx, u.phases[ok].astype(np.int64)] = True
    return counters, du, present, np.asarray(blk.ks), np.asarray(blk.accepted, bool)


def load_dev_stream(name, devsets=None):
    """The development capture work/devsets/<name>.npz as a Stream (every phase present, as freetruth_role0.py does)."""
    path = Path(devsets or DEVSETS) / ('%s.npz' % name)
    if not path.is_file():
        raise Refusal(['missing_devset'], {'file': str(path)})
    with np.load(path, allow_pickle=False) as z:
        counters, du, ks, accepted = z['counters'], z['du'], z['ks'], z['accepted']
    present = np.ones((len(counters), 3), bool)
    return build_stream(counters, du, present, ks, accepted)


def load_block_stream(out_dir, khz, report):
    """The role-0 Stream of one frequency-block of a block output tree. report: the report.json dict. Refuses as
    interface.read_frequency_block does (valid_false, partial, legacy_choice, manifest_mismatch, ...); a frequency with no
    entry in the report is the refusal frequency_absent."""
    interface = _sibling('interface')
    blk = interface.read_frequency_block(out_dir, khz, report)
    if blk is None:
        raise Refusal(['frequency_absent'], {'frequency_khz': int(khz)})
    return build_stream(*arrays_from_block(blk))


# ----------------------------------------------------------------------------------------------------------------
# the decoder
# ----------------------------------------------------------------------------------------------------------------
def evs_decoder(path=None, rate_khz=RATE_KHZ):
    """A decode(frames, keep) -> int16 PCM of len(frames) * 640 samples that runs the stock EVS_dec on a G.192 stream (kept
    frames as received, erased frames elsewhere; the decoder conceals the erased ones, and frames erased before the first kept
    one decode to silence). A stream with no kept frame decodes to silence here: EVS_dec writes nothing when it never sees a
    good frame (it learns the bit rate from the first one), and the development decoder's all-erased output is exactly silence
    (ESR 0.0 dB in freetruth_role0.json)."""
    path = Path(path or DECODER)
    if not path.is_file():
        raise Refusal(['decoder_missing'], {'file': str(path)})
    write_g192 = _repo.import_script('group_key_audit').write_g192

    def decode(frames, keep):
        keep = np.asarray(keep, bool)
        n = len(frames)
        if not keep.any():
            return np.zeros(n * FRAME, np.int16)
        with tempfile.TemporaryDirectory() as tmp:
            stream, raw = os.path.join(tmp, 's.192'), os.path.join(tmp, 's.raw')
            write_g192(stream, np.ascontiguousarray(frames), keep)
            p = subprocess.run([str(path), '-q', '-no_delay_cmp', str(rate_khz), stream, raw], capture_output=True)
            if p.returncode:
                raise RuntimeError('EVS_dec failed: ' + p.stderr.decode(errors='replace')[-500:])
            pcm = np.fromfile(raw, '<i2')
        if len(pcm) != n * FRAME:
            raise RuntimeError('EVS_dec wrote %d samples for %d frames' % (len(pcm), n))
        return pcm

    decode.sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    return decode


# ----------------------------------------------------------------------------------------------------------------
# the scores (pure)
# ----------------------------------------------------------------------------------------------------------------
def frame_metrics(x, ref, frames):
    """Per-frame figures of the 640-sample frames `frames` (indices) of x against ref: active (reference energy above
    -60 dBFS), fr (reference energy), fe (error energy), lsd_lo (50-8000 Hz) and lsd_hi (8-16 kHz) log-spectral distance in dB
    (Hann window, 20 log10(|X| + 1) per bin, root mean square over the bins of the band)."""
    idx = np.asarray(frames, np.int64)
    nf = min(len(x), len(ref)) // FRAME
    idx = idx[(idx >= 0) & (idx < nf)]
    xs = np.asarray(x[:nf * FRAME]).reshape(nf, FRAME)[idx].astype(np.float32)
    rs = np.asarray(ref[:nf * FRAME]).reshape(nf, FRAME)[idx].astype(np.float32)
    fr = (rs ** 2).sum(1)
    fe = ((xs - rs) ** 2).sum(1)
    wnd = np.hanning(FRAME).astype(np.float32)
    s = (20 * np.log10(np.abs(np.fft.rfft(xs * wnd, axis=1)) + 1) - 20 * np.log10(np.abs(np.fft.rfft(rs * wnd, axis=1)) + 1))
    fq = np.fft.rfftfreq(FRAME, 1 / RATE_HZ)
    lo, hi = (fq >= 50) & (fq < 8000), (fq >= 8000) & (fq < 16000)
    active = fr > FRAME * (32768 * 10 ** (ACTIVE_FLOOR_DBFS / 20)) ** 2
    return dict(frames=idx, active=active, fr=fr, fe=fe, lsd_lo=np.sqrt((s[:, lo] ** 2).mean(1)),
                lsd_hi=np.sqrt((s[:, hi] ** 2).mean(1)))


def region(fm, select):
    """Scores over the active frames of fm whose frame index is in the boolean mask `select` (over all frames), or None when
    there is none. esr_db = 10 log10(error energy) - 10 log10(reference energy), 1e-3 added to each sum; the means are float64."""
    a = fm['active'] & select[fm['frames']]
    if not a.any():
        return None
    fe = float(fm['fe'][a].astype(np.float64).sum())
    fr = float(fm['fr'][a].astype(np.float64).sum())
    return dict(n=int(a.sum()), esr_db=float(10 * np.log10(fe + 1e-3) - 10 * np.log10(fr + 1e-3)),
                lsd_lo=float(fm['lsd_lo'][a].astype(np.float64).mean()), lsd_hi=float(fm['lsd_hi'][a].astype(np.float64).mean()))


def equivalent_erasure(value, percents, values):
    """The i.i.d. erasure percentage whose calibration score equals value: linear interpolation on the running maximum of the
    calibration scores (which makes the curve monotone); inf when value is above the last point. On a flat stretch of the curve
    (a small class where 2 or 5 percent erases no word, so several points score the same) the FIRST point of the stretch is
    returned, so a perfect decode reads 0 percent; freetruth_role0.py calls numpy interp there, which is undefined on repeated
    abscissae, and the two agree wherever the curve rises strictly (every class of the development captures)."""
    yy = np.maximum.accumulate(np.asarray(values, float))
    if not value <= yy[-1]:
        return float('inf')
    i = int(np.searchsorted(yy, value, side='left'))           # first calibration point scoring at least value
    if i == 0 or yy[i] == value:
        return float(percents[i])
    return float(percents[i - 1] + (value - yy[i - 1]) / (yy[i] - yy[i - 1]) * (percents[i] - percents[i - 1]))


def draws_for(stream, name, draw):
    """The random numbers of one draw, in the order of freetruth_role0.py: for k = 0..9 the xor bytes of every role-0 word
    (uniform 1..255, shape (n_role0, 10 - k)), then for each calibration percent the erasure mask over all frames."""
    rng = np.random.default_rng([SEED, SEED_TAG, int(draw), sum(map(ord, name))])
    n0 = len(stream.role0)
    xor = {k: rng.integers(1, 256, (n0, len(KEY_COLS) - (k + 1))).astype(np.uint8) for k in RANDOMFILL_K}
    erase = {p: rng.random(stream.n) < p / 100 for p in ERASURE_PERCENT}
    return xor, erase


def randomfill_frames(stream, k, xor):
    """frames with the masked bytes j > k of every role-0 word XORed with xor (the bytes j0..jk stay right)."""
    f = stream.frames.copy()
    f[np.ix_(stream.role0, KEY_COLS[k + 1:])] ^= xor
    return f


# ----------------------------------------------------------------------------------------------------------------
# the run
# ----------------------------------------------------------------------------------------------------------------
def run_truth(stream, decode, name, arms=ARMS, draws=DRAWS, calibrate=True, log=None):
    """Score the arms against the exact decode of the stream. decode(frames, keep) -> int16 PCM (evs_decoder() or a stand-in).

    Returns {name, constants, role0_words, rows, calibration, summary}. A row is {strategy, draw, cls, n, esr_db, lsd_lo, lsd_hi,
    eq_esr_db, eq_lsd_lo, eq_lsd_hi}; the exact and conceal arms have draw 0 only; the eq_ fields are None without calibration.
    Refuses (Refusal no_role0_words) a stream with no role-0 word."""
    unknown = [a for a in arms if a not in ARMS]
    if unknown:
        raise ValueError('unknown arms %s; the arms are %s' % (unknown, list(ARMS)))
    if not len(stream.role0):
        raise Refusal(['no_role0_words'], {'run': name})
    say = log or (lambda *a: None)
    masks = {c: stream.class_mask(c) for c in CLASSES}
    truth = decode(stream.frames, stream.keep)
    say(name, 'truth decoded')
    r0 = stream.role0
    rows = []

    def score(strategy, draw, pcm):
        got = score_region_only(pcm, truth, r0, masks)
        for c, r in got.items():
            rows.append(dict(strategy=strategy, draw=draw, cls=c, **r))
        return got

    exact = score_region_only(truth, truth, r0, masks)          # nothing erased, nothing wrong: also the 0 percent point
    if 'exact' in arms:
        for c, r in exact.items():
            rows.append(dict(strategy='exact', draw=0, cls=c, **r))
    if 'conceal' in arms:
        score('conceal', 0, np.zeros_like(truth))               # all role-0 words erased: the decoder never starts
    randomfill = [a for a in arms if a.startswith('randomfill_')]
    cal = {c: {m: {p: [] for p in ERASURE_PERCENT} for m in METRICS} for c in CLASSES}
    for draw in range(draws if (randomfill or calibrate) else 0):
        xor, erase = draws_for(stream, name, draw)
        for a in randomfill:
            k = int(a.split('_')[1])
            score(a, draw, decode(randomfill_frames(stream, k, xor[k]), stream.keep))
            say(name, a, 'draw', draw)
        if calibrate:
            for p in ERASURE_PERCENT:
                if p == 0:
                    got = exact
                else:
                    keep = stream.keep.copy()
                    keep[stream.keep & erase[p]] = False
                    got = score_region_only(decode(stream.frames, keep), truth, r0, masks)
                    say(name, 'calibration', p, 'draw', draw)
                for c, r in got.items():
                    for m in METRICS:
                        cal[c][m][p].append(r[m])
    curves = None
    if calibrate:
        curves = {c: {m: [float(np.mean(cal[c][m][p])) if cal[c][m][p] else float('nan') for p in ERASURE_PERCENT]
                      for m in METRICS} for c in CLASSES if cal[c]['lsd_lo'][ERASURE_PERCENT[-1]]}
    for r in rows:
        for m in METRICS:
            r['eq_' + m] = (equivalent_erasure(r[m], ERASURE_PERCENT, curves[r['cls']][m])
                            if curves is not None and r['cls'] in curves else None)
    return {'name': name, 'constants': constants(), 'role0_words': stream.role0_words(), 'rows': rows,
            'calibration': curves, 'summary': summarise(rows)}


def score_region_only(pcm, truth, frames_idx, masks):
    fm = frame_metrics(pcm, truth, frames_idx)
    return {c: r for c in CLASSES for r in [region(fm, masks[c])] if r is not None}


def constants():
    return {'rate_hz': RATE_HZ, 'frame': FRAME, 'active_floor_dbfs': ACTIVE_FLOOR_DBFS, 'erasure_percent': list(ERASURE_PERCENT),
            'draws': DRAWS, 'seed': [SEED, SEED_TAG, 'draw', 'sum of the code points of the run name'],
            'classes': list(CLASSES), 'arms': list(ARMS)}


def summarise(rows):
    """{class: {strategy: {n, esr_db, lsd_lo, lsd_hi, eq_lsd_lo (mean over draws; inf stays inf), draws}}}."""
    acc = {}
    for r in rows:
        acc.setdefault(r['cls'], {}).setdefault(r['strategy'], []).append(r)
    out = {}
    for c, per in acc.items():
        for s, rs in per.items():
            eq = [x['eq_lsd_lo'] for x in rs]
            out.setdefault(c, {})[s] = dict(
                n=rs[0]['n'], draws=len(rs), esr_db=float(np.mean([x['esr_db'] for x in rs])),
                lsd_lo=float(np.mean([x['lsd_lo'] for x in rs])), lsd_hi=float(np.mean([x['lsd_hi'] for x in rs])),
                eq_lsd_lo=None if any(e is None for e in eq) else float(np.mean(eq)))
    return out


def report_lines(result):
    """The text of a run: one header line and a table per class of (equivalent erasure percent | raw LSD 50-8000 Hz)."""
    w = result['role0_words']
    lines = ['%s: %s: role-0 words of accepted groups tcx20 %d, hq %d, acelp %d, other %d'
             % (LABEL, result['name'], w['tcx20'], w['hq'], w['acelp'], w['other'])]
    for c in CLASSES:
        per = result['summary'].get(c)
        if not per:
            continue
        lines.append('  [%s] role-0-as-hidden over %d active frames (equivalent erasure %% | raw LSD 50-8000 Hz)'
                     % (c, next(iter(per.values()))['n']))
        for s in ARMS:
            if s in per:
                e = per[s]['eq_lsd_lo']
                lines.append('    %-14s %6s | %6.2f' % (s, 'n/a' if e is None else '%.1f' % e, per[s]['lsd_lo']))
    return lines


# ----------------------------------------------------------------------------------------------------------------
# command line
# ----------------------------------------------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description=(__doc__ or '').split('\n\n')[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--dev', action='append', metavar='NAME', help='development capture work/devsets/NAME.npz (repeatable; '
                                                                    'each is its own run, never pooled)')
    src.add_argument('--block', metavar='OUT', help='a block output tree (needs --khz and --report)')
    ap.add_argument('--khz', type=int, help='frequency of the frequency-block (with --block)')
    ap.add_argument('--report', metavar='JSON', help='report.json of the block (default OUT/report.json)')
    ap.add_argument('--name', help='run name (default: the dev name, or block-<khz>); it enters the seed')
    ap.add_argument('--arms', nargs='+', default=list(ARMS), choices=ARMS, help='arms to score (default: all)')
    ap.add_argument('--draws', type=int, default=DRAWS)
    ap.add_argument('--no-calibration', action='store_true', help='skip the erasure calibration (eq_ fields stay null)')
    ap.add_argument('--decoder', help='EVS_dec binary (default work/evs_gcc_independent/EVS_dec)')
    ap.add_argument('--out', metavar='JSON', help='write the results as JSON (keys sorted; inf is written as Infinity, as '
                                                  'examples/dec05/music/ea/freetruth_role0.json does)')
    a = ap.parse_args(argv)
    if a.block and a.khz is None:
        ap.error('--block needs --khz')
    if a.dev:
        if a.name and len(a.dev) != 1:
            ap.error('--name needs exactly one --dev')
        jobs = [(a.name or d, d) for d in a.dev]
    else:
        jobs = [(a.name or 'block-%d' % a.khz, None)]
    runs, refused = [], 0
    try:
        decode = evs_decoder(a.decoder)
    except Refusal as exc:
        print('%s: NOT MEASURED (%s)' % (LABEL, ','.join(exc.reasons)))
        return 2
    for label, dev in jobs:
        try:
            if dev is not None:
                stream = load_dev_stream(dev)
            else:
                rep = Path(a.report) if a.report else Path(a.block) / 'report.json'
                stream = load_block_stream(a.block, a.khz, json.loads(rep.read_text(encoding='ascii')))
            res = run_truth(stream, decode, label, arms=tuple(a.arms), draws=a.draws, calibrate=not a.no_calibration,
                            log=lambda *x: print(*x, file=sys.stderr, flush=True))
        except Refusal as exc:
            refused += 1
            print('%s: %s: NOT MEASURED (%s)' % (LABEL, label, ','.join(exc.reasons)))
            runs.append({'name': label, 'measured': False, 'reasons': exc.reasons, 'detail': exc.detail})
            continue
        res['measured'] = True
        res['decoder_sha256'] = decode.sha256
        runs.append(res)
        print('\n'.join(report_lines(res)))
    if a.out:
        Path(a.out).write_text(json.dumps({'runs': runs}, sort_keys=True, indent=1) + '\n', encoding='ascii')
    return 2 if refused else 0


if __name__ == '__main__':
    sys.exit(main())
