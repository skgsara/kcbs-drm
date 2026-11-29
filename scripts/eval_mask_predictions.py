"""Score blind mask-byte predictions against the benchmark truth.

Inputs
  --truth   <split>.<task>.truth.npz from scripts/build_mask_benchmark.py tasks
  --inputs  the matching .inputs.npz (default: derived from --truth); needed for
            the mode-conditioned prior baseline
  --predictions  JSON or npz with one entry per (group id, role, byte j):

  JSON  {"format": "kcbs-mask-predictions/1", "method": "...", "split": "dev", "task": "T1",
         "items": [
           {"group": "<group id>", "role": 1, "j": 0, "logp": [256 numbers, null = -inf]},
           {"group": "...", "role": 1, "j": 1, "probs": [256 probabilities]},
           {"group": "...", "role": 1, "j": 2, "candidates": [17, 200], "candidate_probs": [0.7, 0.2]},
           {"group": "...", "role": 1, "j": 3, "candidates": [5, 9, 77], "confidence": 0.9}]}
  npz   arrays group (str), role (int), j (int) plus one of logp (n,256), probs (n,256) or
        candidates (n,K, -1 padded) with candidate_probs (n,K) and/or confidence (n,)

  Every prediction becomes a 256-way distribution. logp is soft-maxed (it need not be
  normalised). candidate_probs leave the remaining mass uniform over unlisted values.
  A ranked list with only a confidence c gets p(first) = c and the other 255 values
  share 1 - c with weight 1 + 1/(k-1) for listed rank k >= 2 and weight 1 for unlisted
  values. Ranks 2.. keep their listed order; the first candidate stays on top only when
  c exceeds the rank-2 share 2(1 - c)/(sum of weights), i.e. c above about 0.8% for a
  short list (a lower c is scored as given). Submit logp vectors for exact bit marginals.
  Target items with no prediction are scored as uniform and counted as missing.

Metrics (per task, per (role, j), per capture and on the strict-label subset)
  bytes  tie-aware top-1 and top-k accuracy, mid-rank of the truth, log2 loss,
         accuracy-vs-coverage at confidence thresholds (confidence = max probability),
         and the largest confidence-ranked set reaching 98% / 99.5% precision
  bits   bit marginals P(bit = 1) summed from the distribution (bit 0 = MSB); bits
         called at >= 98% and >= 99.5% precision (largest confidence-ranked set whose
         empirical precision reaches the target, cut only between distinct confidences),
         bits per group, and calibration at nominal confidence 0.98 / 0.995
  roles  within-role consistency: (group, role) cells whose target bytes are all
         recovered (top-1), and all called and correct at confidence thresholds
  --frozen-thresholds dev_metrics.json applies the DEV-chosen confidence thresholds
  to this set (the pre-registered way to score TEST).

Readout (amendment 1 patch; the full JSON 'conventions' entry repeats these rules)
  abstention  a target item without a prediction is scored as uniform (tie-aware top-1 1/256,
              log2 loss 8 bits), is never called (frozen rows, empirical at-precision cuts and
              nominal-confidence rows all skip it) and is counted: every block carries
              'provided' and 'missing'.
  frozen      bytes|bits.frozen[p] calls an item (bit) iff confidence >= T(p) and the item has a
              prediction. Each row carries cp95 (two-sided 95% Clopper-Pearson interval of
              correct/called) and cp95_lower, and 'missing_excluded' (abstentions at or above T,
              normally 0). A null / +inf T calls nothing. The rows appear in the main block,
              per_role_j, per_capture, strict_subset and the extra blocks.
  thresholds  --frozen-thresholds takes an evaluator metrics JSON (block --frozen-key, default
              'method', thresholds from <unit>.at_precision) or the registered item-4 file
              (format kcbs-catchup-B-thresholds/1: methods.<--frozen-key>.primary.T only; null =
              +inf). Both are validated before any truth file is opened.
  printed     the printed summary is a convenience. With --frozen-thresholds its 'frozen' entries
              are the frozen rows; oracle cuts appear only under 'empirical'. Without it the
              legacy keys bits_per_group_98 / _995 are empirical (oracle) counts, not a readout.
  sealed      test.* / syn-test.* truth refuses to run without --frozen-thresholds, and refuses
              thresholds fitted on the same truth file.
  extra       --exclude-items FILE adds block 'exclude_items' (the main block minus the listed
              (counter or group id, role, j) items); --stratum mode-class adds block 'strata':
              groups whose present role-1 frames have mode bytes 0x50-0x5F in >= 50% of cases
              vs the rest. Neither changes the main block.

Baselines computed on the same items
  uniform     every byte value equally likely
  mode_prior  per (exact mode byte, keyed payload bit) P(clear bit = 1) learned only from
              DEV clear role-0 plaintext; each mask bit is a log-likelihood vote over the
              received frames of its role (idea of work/understand/evs/p1_prior_vote.py).
              Items from a training capture are scored with that capture left out.
"""
import argparse
from collections import defaultdict
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FORMAT = 'kcbs-mask-eval/1'
PREDICTION_FORMAT = 'kcbs-mask-predictions/1'
SPLIT_JSON = ROOT/'examples/nov28/blind-mask-benchmark/split.json'
MASK_BYTES = 44
KEYED = np.arange(0, 32, 3)
BITS = ((np.arange(256)[:, None] >> (7 - np.arange(8))) & 1).astype(np.float64)   # (256, 8), MSB first
CONF_THRESHOLDS = (0.0, 0.25, 0.5, 0.75, 0.9, 0.95, 0.98, 0.99, 0.995, 0.999)
PRECISION_TARGETS = (0.98, 0.995)
TOPK = (1, 2, 4, 8, 16)
PROB_FLOOR = 1e-12
PRIOR_ALPHA = 0.5
CP_ALPHA = 0.05                                   # two-sided 95% Clopper-Pearson intervals
SEALED_SPLITS = ('test', 'syn-test')              # protocol rule 3: scored once, frozen thresholds only
SEALED_PREFIXES = tuple(f'{s}.' for s in SEALED_SPLITS)
B_THRESHOLDS_FORMAT = 'kcbs-catchup-B-thresholds/'
MODE_CLASS = (0x50, 0x5F)                         # --stratum mode-class: inclusive mode-byte range
MODE_CLASS_SHARE = 0.5                            # share of present role-1 frames in MODE_CLASS
CONVENTIONS = dict(
    abstention='A target item without a prediction is an abstention: it is scored as uniform (tie-aware top-1 '
               '1/256, log2 loss 8 bits), it is never called (frozen rows, empirical at-precision cuts and '
               'nominal-confidence rows skip it) and it is counted as "missing" in every block. Coverage rows '
               'count every target item; an abstention has confidence 1/256 and enters only the 0.0 row.',
    frozen='bytes|bits.frozen[p]: items (bits) with a prediction and confidence >= the supplied threshold T(p). '
           'This is the readout of protocol rule 3 / registration item 4. A null threshold means +inf: nothing '
           'is called. missing_excluded counts abstentions at or above T (they are not called).',
    cp95='cp95 = two-sided 95% Clopper-Pearson interval of achieved precision correct/called (beta quantiles '
         '0.025 and 0.975; a fractional correct count from tie credit is used as a real beta parameter), '
         'rounded outward to 6 decimals; cp95_lower = its lower end; null when nothing is called.',
    empirical='bytes|bits.at_precision, per_capture.bits_at_precision and the printed "empirical" entries are '
              'oracle cuts chosen on the scored set itself (largest confidence-ranked set of items with '
              'predictions reaching precision p, never splitting equal confidences). They are not a readout.',
    ties='Byte top-1 is tie-aware (truth tied with k values at the top earns 1/k); a bit whose P(1) is within '
         'numpy isclose of 0.5 earns 0.5. Called counts include such fractional credit in "correct".',
    baselines_frozen='Frozen rows of baseline blocks use the thresholds of --frozen-key, not thresholds fitted '
                     'for the baseline.')


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def file_record(path):
    path = Path(path).resolve()
    try:
        shown = str(path.relative_to(ROOT))
    except ValueError:
        shown = str(path)
    return dict(path=shown, sha256=sha256_file(path))


# --------------------------------------------------------------------------- truth and items

def load_npz(path):
    with np.load(path, allow_pickle=False) as d:
        return {k: d[k] for k in d.files}


def truth_items(truth):
    """Flatten target cells into items ordered by (group, mask index)."""
    g, m = np.nonzero(truth['target'])
    value = truth['truth'][g, m].astype(np.int64)
    if np.any((value < 0) | (value > 255)):
        raise ValueError('target cell without a truth byte')
    strict = truth['strict'][g] if 'strict' in truth else np.zeros(len(g), bool)
    return dict(group=g, index=m, role=m // 11, j=m % 11, value=value,
                group_id=truth['group_id'][g], capture=truth['capture'][g], strict=strict.astype(bool))


# --------------------------------------------------------------------------- predictions

def normalise_logp(logp):
    logp = np.asarray(logp, np.float64)
    if logp.shape[-1] != 256 or np.isnan(logp).any() or np.isposinf(logp).any():
        raise ValueError('logp needs 256 finite-or--inf values per item')
    top = logp.max(axis=-1, keepdims=True)
    if np.isneginf(top).any():
        raise ValueError('logp row with no finite value')
    p = np.exp(logp - top)
    return p/p.sum(axis=-1, keepdims=True)


def normalise_probs(probs):
    probs = np.asarray(probs, np.float64)
    if probs.shape[-1] != 256 or not np.isfinite(probs).all() or (probs < 0).any():
        raise ValueError('probs needs 256 finite non-negative values per item')
    total = probs.sum(axis=-1, keepdims=True)
    if (total <= 0).any():
        raise ValueError('probs row sums to zero')
    return probs/total


def candidates_to_probs(candidates, candidate_probs=None, confidence=None):
    """256-way distribution from a ranked candidate list (see module docstring)."""
    cands = [int(c) for c in candidates if int(c) >= 0]
    if not cands or len(set(cands)) != len(cands) or any(c > 255 for c in cands):
        raise ValueError(f'candidates must be distinct bytes, got {list(candidates)}')
    p = np.zeros(256)
    listed = np.zeros(256, bool)
    listed[cands] = True
    if candidate_probs is not None:
        cp = np.asarray([float(x) for x in candidate_probs][:len(cands)], np.float64)
        if len(cp) != len(cands) or not np.isfinite(cp).all() or (cp < 0).any():
            raise ValueError('candidate_probs must give one finite non-negative value per candidate')
        total = cp.sum()
        if total > 1:
            cp, total = cp/total, 1.0
        p[cands] = cp
        rest = 1.0 - total
        if rest > 0:
            if listed.all():
                p /= p.sum()
            else:
                p[~listed] = rest/(~listed).sum()
        return p/p.sum()
    if confidence is None or not 0 <= float(confidence) <= 1:
        raise ValueError('a candidate list needs candidate_probs or a confidence in [0, 1]')
    c = float(confidence)
    weights = np.ones(256)
    for k, value in enumerate(cands[1:], start=2):
        weights[value] = 1 + 1/(k - 1)
    weights[cands[0]] = 0
    p = (1 - c)*weights/weights.sum()
    p[cands[0]] = c
    return p/p.sum()


def read_predictions(path):
    """{(group id, role, j): distribution} and metadata from a JSON or npz predictions file."""
    path = Path(path)
    table, meta = {}, {}

    def put(key, p):
        if key in table:
            raise ValueError(f'duplicate prediction for {key}')
        table[key] = p

    if path.suffix == '.npz':
        d = load_npz(path)
        groups, roles, js = d['group'], d['role'].astype(int), d['j'].astype(int)
        if groups.dtype.kind == 'S':        # str(np.bytes_(b'g')) is "b'g'", which would match no item
            groups = np.char.decode(groups, 'utf-8')
        if 'logp' in d:
            dist = normalise_logp(d['logp'])
        elif 'probs' in d:
            dist = normalise_probs(d['probs'])
        elif 'candidates' in d:
            cp = d.get('candidate_probs')
            conf = d.get('confidence')
            dist = np.array([candidates_to_probs(d['candidates'][i], None if cp is None else cp[i],
                                                 None if conf is None else conf[i]) for i in range(len(groups))])
        else:
            raise ValueError('npz predictions need logp, probs or candidates')
        for g, r, j, p in zip(groups, roles, js, dist):
            put((str(g), int(r), int(j)), p)
        for key in ('method', 'split', 'task'):
            if key in d:
                meta[key] = str(d[key])
        return table, meta
    doc = json.loads(path.read_text(encoding='utf-8'))
    items = doc.get('items', doc.get('predictions'))
    if not isinstance(items, list):
        raise ValueError('JSON predictions need an "items" list')
    for item in items:
        key = (str(item['group']), int(item['role']), int(item['j']))
        if 'logp' in item:
            p = normalise_logp([-np.inf if v is None else float(v) for v in item['logp']])
        elif 'probs' in item:
            p = normalise_probs(item['probs'])
        elif 'candidates' in item:
            p = candidates_to_probs(item['candidates'], item.get('candidate_probs'), item.get('confidence'))
        else:
            raise ValueError(f'prediction {key} has no logp, probs or candidates')
        put(key, p)
    meta = {k: doc[k] for k in ('format', 'method', 'split', 'task') if k in doc}
    return table, meta


def item_keys(items):
    """(group id, role, j) per item; group ids stored as bytes are decoded."""
    gids = items['group_id']
    if np.asarray(gids).dtype.kind == 'S':
        gids = np.char.decode(np.asarray(gids), 'utf-8')
    return [(str(g), int(r), int(j)) for g, r, j in zip(gids, items['role'], items['j'])]


def align(table, items):
    """Distribution per item (uniform where missing), provided flags, count of unused entries.

    A missing item is an abstention: uniform here, never called by any threshold (summarize() gets
    the provided flags), counted as missing in every block."""
    n = len(items['value'])
    P = np.full((n, 256), 1/256)
    provided = np.zeros(n, bool)
    keys = item_keys(items)
    if len(set(keys)) != n:
        raise ValueError('target items repeat a (group id, role, j) key; a prediction would score twice')
    for i, key in enumerate(keys):
        if key in table:
            P[i] = table[key]
            provided[i] = True
    return P, provided, len(set(table) - set(keys))


def unused_examples(table, items, limit=5):
    """A few prediction keys that match no target item (sorted), to diagnose key-format mismatches."""
    return [list(k) for k in sorted(set(table) - set(item_keys(items)))[:limit]]


# --------------------------------------------------------------------------- metrics

def byte_scores(P, value):
    """Per item: p(truth), confidence, tie-aware top-k, mid-rank and log2 loss."""
    n = len(value)
    pt = P[np.arange(n), value]
    greater = (P > pt[:, None]).sum(axis=1)
    ties = (P == pt[:, None]).sum(axis=1)            # includes the truth itself
    rank = 1 + greater + 0.5*(ties - 1)
    topk = {k: np.clip((k - greater)/ties, 0, 1) for k in TOPK}
    return dict(p_true=pt, confidence=P.max(axis=1), rank=rank, topk=topk,
                log2_loss=-np.log2(np.maximum(pt, PROB_FLOOR)))


def coverage_curve(conf, correct, thresholds=CONF_THRESHOLDS):
    rows = []
    for t in thresholds:
        called = conf >= t
        rows.append(dict(threshold=t, called=int(called.sum()), coverage=round(float(called.mean()), 6) if len(conf) else 0,
                         accuracy=round(float(correct[called].mean()), 6) if called.any() else None))
    return rows


def at_precision(conf, correct, target):
    """Largest confidence-ranked set with empirical precision >= target (cuts between distinct values)."""
    conf = np.asarray(conf, np.float64).ravel()
    correct = np.asarray(correct, np.float64).ravel()
    if not len(conf):
        return dict(called=0, correct=0.0, precision=None, threshold=None)
    order = np.argsort(-conf, kind='stable')
    c, ok = conf[order], np.cumsum(correct[order])
    count = np.arange(1, len(c) + 1)
    boundary = np.append(c[1:] != c[:-1], True)
    good = boundary & (ok >= target*count - 1e-9)
    if not good.any():
        return dict(called=0, correct=0.0, precision=None, threshold=None)
    i = np.flatnonzero(good)[-1]
    return dict(called=int(count[i]), correct=round(float(ok[i]), 3), precision=round(float(ok[i]/count[i]), 6),
                threshold=float(c[i]))


def _expand(provided, shape):
    """Per-item provided flags broadcast to per-bit (n, 8) or per-item (n,) shape, flattened."""
    provided = np.asarray(provided, bool)
    return np.broadcast_to(provided.reshape((-1,) + (1,)*(len(shape) - 1)), shape).ravel()


def _called(conf, threshold, provided=None):
    """Called mask (conf >= threshold, abstentions never) and the number of abstentions at/above it."""
    conf = np.asarray(conf)
    called = conf.ravel() >= threshold
    if provided is None:
        return called, 0
    have = _expand(provided, conf.shape)
    return called & have, int((called & ~have).sum())


def at_threshold(conf, correct, threshold, provided=None):
    called, _ = _called(conf, threshold, provided)
    correct = np.asarray(correct, np.float64).ravel()
    return dict(threshold=threshold, called=int(called.sum()), correct=round(float(correct[called].sum()), 3),
                precision=round(float(correct[called].mean()), 6) if called.any() else None)


# --------------------------------------------------------------------------- Clopper-Pearson

def _betacf(a, b, x):
    """Continued fraction of the regularized incomplete beta function (modified Lentz)."""
    tiny, eps = 1e-300, 1e-15
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab*x/qap
    d = 1.0/(d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 200000):
        m2 = 2*m
        for aa in (m*(b - m)*x/((qam + m2)*(a + m2)), -(a + m)*(qab + m)*x/((a + m2)*(qap + m2))):
            d = 1.0 + aa*d
            d = 1.0/(d if abs(d) > tiny else tiny)
            c = 1.0 + aa/c
            c = c if abs(c) > tiny else tiny
            h *= d*c
        if abs(d*c - 1.0) < eps:
            return h
    raise ArithmeticError(f'incomplete beta continued fraction did not converge (a={a}, b={b}, x={x})')


def beta_cdf(x, a, b):
    """Regularized incomplete beta I_x(a, b) for real a, b > 0 (pure Python)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    log_front = a*math.log(x) + b*math.log1p(-x) - (math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b))
    if x < (a + 1.0)/(a + b + 2.0):
        return math.exp(log_front)*_betacf(a, b, x)/a
    return 1.0 - math.exp(log_front)*_betacf(b, a, 1.0 - x)/b


def beta_ppf_fallback(q, a, b):
    """Quantile of Beta(a, b) by bisection on beta_cdf (used only when scipy is unavailable)."""
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5*(lo + hi)
        if mid in (lo, hi):
            break
        if beta_cdf(mid, a, b) < q:
            lo = mid
        else:
            hi = mid
    return 0.5*(lo + hi)


def _beta_ppf(q, a, b):
    try:
        from scipy.stats import beta
    except ImportError:                           # pragma: no cover - scipy is in requirements.txt
        return beta_ppf_fallback(q, a, b)
    return float(beta.ppf(q, a, b))


def clopper_pearson(k, n, alpha=CP_ALPHA, ppf=None):
    """Two-sided (1 - alpha) Clopper-Pearson interval for k successes in n trials, (None, None) if n == 0.

    k may be fractional (tie credit); it enters the beta quantiles as a real parameter. Bounds are
    rounded outward (lower down, upper up) to 6 decimals so a printed bound never overstates."""
    ppf = ppf or _beta_ppf
    n = int(n)
    if n <= 0:
        return None, None
    k = min(max(float(k), 0.0), float(n))
    lo = 0.0 if k <= 0 else ppf(alpha/2, k, n - k + 1)
    hi = 1.0 if k >= n else ppf(1 - alpha/2, k + 1, n - k)
    return math.floor(lo*1e6)/1e6, math.ceil(hi*1e6)/1e6


def frozen_row(conf, correct, threshold, provided=None, groups=None):
    """A frozen-threshold readout row: the at_threshold numbers plus abstention and CP fields."""
    called, excluded = _called(conf, threshold, provided)
    correct = np.asarray(correct, np.float64).ravel()
    finite = bool(np.isfinite(threshold))
    row = dict(threshold=float(threshold) if finite else None, called=int(called.sum()),
               correct=round(float(correct[called].sum()), 3),
               precision=round(float(correct[called].mean()), 6) if called.any() else None)
    if groups is not None:
        row['bits_per_group'] = round(row['called']/groups, 4)
    lo, hi = clopper_pearson(float(correct[called].sum()), row['called'])
    row['cp95_lower'] = lo
    row['cp95'] = None if lo is None else [lo, hi]
    row['missing_excluded'] = excluded
    if not finite:
        row['threshold_note'] = 'threshold +inf (no set reached the target where it was fitted): nothing is called'
    if provided is not None:                      # registered rule: an abstention is never called
        assert not (called & ~_expand(provided, np.asarray(conf).shape)).any()
    return row


def bit_scores(P, value):
    p1 = P @ BITS                                         # (n, 8)
    truth = BITS[value]                                   # (n, 8)
    conf = np.maximum(p1, 1 - p1)
    correct = np.where(np.isclose(p1, 0.5), 0.5, ((p1 > 0.5) == (truth > 0.5)).astype(np.float64))
    return p1, conf, correct


def subset(items, sel):
    return {k: v[sel] for k, v in items.items()}


def summarize(P, items, frozen=None, detail=True, provided=None):
    """Metrics for one prediction matrix over one set of items.

    provided: per-item flags (default all True). Items without a prediction are abstentions: they
    keep their (uniform) rows for top-1 / rank / log loss but are never called, neither by the
    empirical at-precision cut, the nominal-confidence rows nor the frozen rows."""
    value = items['value']
    n = len(value)
    provided = np.ones(n, bool) if provided is None else np.asarray(provided, bool)
    if provided.shape != (n,):
        raise ValueError('provided needs one flag per item')
    groups = len(np.unique(items['group'])) if n else 0
    out = dict(items=int(n), groups=int(groups), provided=int(provided.sum()), missing=int(n - provided.sum()))
    if not n:
        return out
    s = byte_scores(P, value)
    top1 = s['topk'][1]
    out['bytes'] = dict(
        top1_accuracy=round(float(top1.mean()), 6),
        topk_accuracy={str(k): round(float(v.mean()), 6) for k, v in s['topk'].items()},
        mean_rank=round(float(s['rank'].mean()), 3), median_rank=float(np.median(s['rank'])),
        mean_log2_loss=round(float(s['log2_loss'].mean()), 4),
        mean_confidence=round(float(s['confidence'].mean()), 6),
        coverage=coverage_curve(s['confidence'], top1),
        at_precision={str(t): at_precision(s['confidence'][provided], top1[provided], t) for t in PRECISION_TARGETS})
    _, bconf, bcorrect = bit_scores(P, value)
    out['bits'] = dict(
        bits=int(bconf.size), accuracy=round(float(bcorrect.mean()), 6),
        at_precision={}, at_nominal_confidence={})
    for t in PRECISION_TARGETS:
        row = at_precision(bconf[provided], bcorrect[provided], t)
        row['bits_per_group'] = round(row['called']/groups, 4)
        out['bits']['at_precision'][str(t)] = row
        nominal = at_threshold(bconf, bcorrect, t, provided)
        nominal['bits_per_group'] = round(nominal['called']/groups, 4)
        out['bits']['at_nominal_confidence'][str(t)] = nominal
    if frozen:
        out['bytes']['frozen'] = {}
        out['bits']['frozen'] = {}
        for t in PRECISION_TARGETS:
            tb = frozen.get('bytes', {}).get(str(t))
            if tb is not None:
                out['bytes']['frozen'][str(t)] = frozen_row(s['confidence'], top1, tb, provided)
            tbit = frozen.get('bits', {}).get(str(t))
            if tbit is not None:
                out['bits']['frozen'][str(t)] = frozen_row(bconf, bcorrect, tbit, provided, groups)
    out['roles'] = role_consistency(items, top1, s['confidence'])
    if detail:
        out['per_role_j'] = {}
        for m in np.unique(items['index']):
            sel = items['index'] == m
            out['per_role_j'][f'r{m // 11}j{m % 11}'] = summarize(P[sel], subset(items, sel), frozen, detail=False,
                                                                  provided=provided[sel])
        out['per_capture'] = {}
        for cap in np.unique(items['capture']):
            sel = items['capture'] == cap
            row = summarize(P[sel], subset(items, sel), frozen, detail=False, provided=provided[sel])
            entry = dict(items=row['items'], groups=row['groups'],
                         top1_accuracy=row['bytes']['top1_accuracy'],
                         mean_rank=row['bytes']['mean_rank'],
                         bits_at_precision=row['bits']['at_precision'],
                         provided=row['provided'], missing=row['missing'],
                         mean_log2_loss=row['bytes']['mean_log2_loss'])
            if frozen:
                entry['frozen'] = dict(bytes=row['bytes']['frozen'], bits=row['bits']['frozen'])
            out['per_capture'][str(cap)] = entry
    return out


def role_consistency(items, top1, conf):
    """(group, role) cells: all target bytes recovered at top-1, and all called and correct."""
    cells = defaultdict(list)
    for i, (g, r) in enumerate(zip(items['group'], items['role'])):
        cells[(int(g), int(r))].append(i)
    exact = np.array([np.prod(top1[ix]) for ix in cells.values()])
    lowest = np.array([conf[ix].min() for ix in cells.values()])
    called = {}
    for t in PRECISION_TARGETS:
        sel = lowest >= t
        called[str(t)] = dict(called=int(sel.sum()), all_correct=round(float(exact[sel].sum()), 3))
    return dict(cells=len(cells), bytes_per_cell=round(len(top1)/max(len(cells), 1), 3),
                all_top1_correct=round(float(exact.sum()), 3), all_top1_rate=round(float(exact.mean()), 6),
                all_called_at_confidence=called)


def evaluate(P, items, frozen=None, provided=None, extra=None):
    """Main block (+ strict subset) for one prediction matrix; extra blocks never change the main block.

    extra: optional dict with 'exclude' (per-item bool, items to drop) and 'exclude_info', and/or
    'stratum' (per-item labels) and 'stratum_info' (see mode_class_strata)."""
    n = len(items['value'])
    provided = np.ones(n, bool) if provided is None else np.asarray(provided, bool)
    out = summarize(P, items, frozen, provided=provided)
    if items['strict'].any() and not items['strict'].all():
        sel = items['strict']
        out['strict_subset'] = summarize(P[sel], subset(items, sel), frozen, detail=False, provided=provided[sel])
    extra = extra or {}
    if 'exclude' in extra:
        keep = ~np.asarray(extra['exclude'], bool)
        block = summarize(P[keep], subset(items, keep), frozen, provided=provided[keep])
        block['exclusion'] = extra.get('exclude_info', {})
        out['exclude_items'] = block
    if 'stratum' in extra:
        labels = np.asarray(extra['stratum'])
        info = extra.get('stratum_info', {})
        out['strata'] = dict(info, blocks={str(name): summarize(P[labels == name], subset(items, labels == name), frozen,
                                                                provided=provided[labels == name])
                                           for name in info.get('names', sorted(set(labels.tolist())))})
    return out


# --------------------------------------------------------------------------- baselines

def uniform_probs(n):
    return np.full((n, 256), 1/256)


class ModePrior:
    """Per (exact mode byte, keyed payload bit) clear-bit counts from role-0 plaintext."""

    def __init__(self, counts, sources):
        self.counts = counts                       # capture -> (256 modes, 88 bits, 2) counts
        self.sources = sources
        self.total = sum(counts.values())

    @classmethod
    def fit(cls, paths):
        counts, sources = {}, []
        for path in paths:
            d = load_npz(path)
            capture = str(d['capture'])
            c = counts.setdefault(capture, np.zeros((256, 88, 2), np.int64))
            frames0 = d['frames'][:, 0::4]                         # (N, 15, 33) role-0 frames
            present0 = d['present'][:, 0::4]
            mask0 = d['mask_label'][:, :11]
            use = d['labelled'] & (mask0 >= 0).all(axis=1)
            plain = frames0[use][:, :, 1 + KEYED] ^ mask0[use][:, None, :].astype(np.uint8)
            keep = present0[use]
            modes = frames0[use][:, :, 0][keep]
            bits = np.unpackbits(plain[keep], axis=1)              # (frames, 88)
            for b in range(88):
                np.add.at(c[:, b, :], (modes, bits[:, b]), 1)
            sources.append(dict(file_record(path), capture=capture, groups=int(use.sum()), frames=int(keep.sum())))
        return cls(counts, sources)

    def counts_for(self, capture):
        """Counts with `capture` left out when it is a training capture (all zeros, hence an
        uninformative prior, when it was the only one)."""
        if capture in self.counts:
            return self.total - self.counts[capture], True
        return self.total, False

    def item_probs(self, frames, present, j, counts):
        """Distribution of one mask byte from the received frames of its role."""
        frames = frames[present]
        if not len(frames):
            return np.full(256, 1/256)
        n = counts[frames[:, 0], 8*j:8*j + 8, :] + PRIOR_ALPHA                 # (f, 8, 2)
        logit1 = np.log(n[..., 1]) - np.log(n[..., 0])                        # log P(clear 1)/P(clear 0)
        recv = np.unpackbits(frames[:, 1 + 3*j][:, None], axis=1).astype(np.float64)   # (f, 8)
        # mask bit 0 -> clear = recv; mask bit 1 -> clear = 1 - recv
        llr = ((2*recv - 1)*logit1).sum(axis=0)                               # log P(m=0)/P(m=1)
        lp0 = -np.logaddexp(0, -llr)
        lp1 = -np.logaddexp(0, llr)
        logp = BITS @ lp1 + (1 - BITS) @ lp0
        return normalise_logp(logp)

    def predict(self, inputs, items):
        index = {str(g): i for i, g in enumerate(inputs['group_id'])}
        P = np.empty((len(items['value']), 256))
        held_out = set()
        cache = {}
        for i, (gid, cap, r, j) in enumerate(zip(items['group_id'], items['capture'], items['role'], items['j'])):
            cap = str(cap)
            if cap not in cache:
                cache[cap] = self.counts_for(cap)
                if cache[cap][1]:
                    held_out.add(cap)
            g = index[str(gid)]
            P[i] = self.item_probs(inputs['frames'][g, r::4], inputs['present'][g, r::4], int(j), cache[cap][0])
        return P, sorted(held_out)


def default_prior_files():
    if not SPLIT_JSON.exists():
        raise SystemExit(f'--prior-train not given and {SPLIT_JSON} is missing')
    doc = json.loads(SPLIT_JSON.read_text(encoding='utf-8'))
    return [ROOT/c['output']['path'] for c in doc['splits']['dev']['captures']]


def _canonical_target(key):
    """'0.995', '0.9950' or 0.995 -> '0.995' when it names a PRECISION_TARGET, else None."""
    try:
        value = float(key)
    except (TypeError, ValueError):
        return None
    for t in PRECISION_TARGETS:
        if abs(value - t) < 1e-12:
            return str(t)
    return None


def _threshold_value(v, where):
    """JSON threshold -> float; null -> +inf (nothing called). NaN, negatives and non-numbers are refused."""
    if v is None:
        return math.inf
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise SystemExit(f'frozen threshold {where} is {v!r}, not a number or null')
    v = float(v)
    if math.isnan(v) or v < 0:
        raise SystemExit(f'frozen threshold {where} is {v!r}; it must be >= 0 or null (= +inf)')
    return v


def load_frozen_thresholds(path, key):
    """(frozen, info): frozen = {'bytes': {target: T}, 'bits': {target: T}} with +inf for null, and a
    provenance record. Reads an evaluator metrics JSON (metrics.<key>.<unit>.at_precision[p].threshold)
    or a registered item-4 file (format kcbs-catchup-B-thresholds/1: methods.<key>.primary.T[unit][p];
    the sensitivity block is never read). Run before any truth file is opened."""
    try:
        doc = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise SystemExit(f'--frozen-thresholds {path}: {exc}')
    info = dict(key=key)
    if str(doc.get('format', '')).startswith(B_THRESHOLDS_FORMAT):
        methods = doc.get('methods', {})
        if key not in methods:
            raise SystemExit(f'--frozen-key {key!r} is not a method of {path}; available: {sorted(methods)}')
        rec = methods[key]
        raw = {u: dict(rec['primary']['T'][u]) for u in ('bytes', 'bits')}
        info.update(source_format=doc['format'], block=f'methods.{key}.primary.T',
                    source_truth_sha256=doc.get('truth_sha256'), source_predictions=rec.get('source'),
                    source_in_sample_on_dev=rec.get('in_sample'))
    else:
        node = doc.get('metrics')
        try:
            for part in key.split('.'):
                node = node[part]
            raw = {u: {t: row['threshold'] for t, row in node[u]['at_precision'].items()} for u in ('bytes', 'bits')}
        except (KeyError, TypeError) as exc:
            raise SystemExit(f'--frozen-thresholds {path}: no metrics.{key}.<bytes|bits>.at_precision block ({exc!r})')
        truth = doc.get('truth') if isinstance(doc.get('truth'), dict) else {}
        info.update(source_format=doc.get('format'), block=f'metrics.{key}.<unit>.at_precision',
                    source_split=doc.get('split'), source_task=doc.get('task'),
                    source_truth_sha256=truth.get('sha256'),
                    source_was_frozen_readout='frozen_thresholds' in doc)
    frozen = {'bytes': {}, 'bits': {}}
    ignored = []
    for u in ('bytes', 'bits'):
        for t, v in raw[u].items():
            c = _canonical_target(t)
            if c is None:
                ignored.append(f'{u} {t}')
            elif c in frozen[u]:
                raise SystemExit(f'--frozen-thresholds {path}: {u} target {c} given twice')
            else:
                frozen[u][c] = _threshold_value(v, f'{u} {t}')
    info['values'] = {u: {t: (v if math.isfinite(v) else None) for t, v in frozen[u].items()} for u in frozen}
    info['infinite'] = [f'{u} {t}' for u in frozen for t, v in frozen[u].items() if not math.isfinite(v)]
    info['absent'] = [f'{u} {t}' for u in frozen for t in map(str, PRECISION_TARGETS) if t not in frozen[u]]
    info['ignored'] = ignored
    return frozen, info


def frozen_thresholds(path, key):
    """Backward-compatible accessor: the threshold dict only (null -> +inf)."""
    return load_frozen_thresholds(path, key)[0]


# --------------------------------------------------------------------------- extra blocks

def _exclude_entry(ident, role, j, where):
    if isinstance(ident, bool) or isinstance(role, bool) or isinstance(j, bool):
        raise SystemExit(f'{where}: booleans are not valid identifiers')
    try:
        role, j = int(role), int(j)
    except (TypeError, ValueError):
        raise SystemExit(f'{where}: role and j must be integers, got {role!r} {j!r}')
    if not (0 <= role <= 3 and 0 <= j <= 10):
        raise SystemExit(f'{where}: role must be 0..3 and j 0..10, got {role} {j}')
    if isinstance(ident, int) or (isinstance(ident, str) and ident.strip().isdigit()):
        return ('counter', int(ident), role, j)
    if isinstance(ident, str) and ident.strip():
        return ('group', ident.strip(), role, j)
    raise SystemExit(f'{where}: {ident!r} is neither a counter nor a group id')


def read_exclude_items(path):
    """Entries ('counter'|'group', id, role, j) from a text file (lines 'counter role j' or
    'group_id role j', comma or whitespace separated, '#' comments, optional header) or a JSON list of
    [id, role, j] / {"counter"|"group": id, "role": r, "j": j} (optionally under "items")."""
    path = Path(path)
    try:
        text = path.read_text(encoding='utf-8')
    except OSError as exc:
        raise SystemExit(f'--exclude-items {path}: {exc}')
    entries = []
    if path.suffix == '.json':
        doc = json.loads(text)
        rows = doc.get('items') if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            raise SystemExit(f'--exclude-items {path}: expected a JSON list (or {{"items": [...]}})')
        for i, r in enumerate(rows):
            where = f'{path} entry {i}'
            if isinstance(r, dict):
                if ('group' in r) == ('counter' in r):
                    raise SystemExit(f'{where}: give exactly one of "counter" or "group"')
                entries.append(_exclude_entry(r.get('group', r.get('counter')), r.get('role'), r.get('j'), where))
            elif isinstance(r, (list, tuple)) and len(r) == 3:
                entries.append(_exclude_entry(*r, where))
            else:
                raise SystemExit(f'{where}: expected [id, role, j] or an object')
    else:
        for lineno, line in enumerate(text.splitlines(), 1):
            parts = [p for p in re.split(r'[\s,;]+', line.split('#', 1)[0].strip()) if p]
            if not parts:
                continue
            if [p.lower() for p in parts] in (['counter', 'role', 'j'], ['group', 'role', 'j']):
                continue
            if len(parts) != 3:
                raise SystemExit(f'{path}:{lineno}: expected "counter role j" or "group_id role j"')
            entries.append(_exclude_entry(*parts, f'{path}:{lineno}'))
    unique = list(dict.fromkeys(entries))
    return unique, len(entries) - len(unique)


def item_counters(items):
    """Counter per item: the integer after the last ':' of the group id (-1 when there is none)."""
    out = []
    for g in item_keys(items):
        tail = g[0].rsplit(':', 1)[-1]
        out.append(int(tail) if ':' in g[0] and tail.isdigit() else -1)
    return np.array(out, np.int64)


def match_exclusions(entries, items):
    """Per-item exclusion mask and a report of matched, unmatched and ambiguous entries."""
    keys = item_keys(items)
    counters = item_counters(items)
    by_group, by_counter, groups_of_counter = defaultdict(list), defaultdict(list), defaultdict(set)
    for i, ((g, r, j), c) in enumerate(zip(keys, counters)):
        by_group[(g, r, j)].append(i)
        by_counter[(int(c), r, j)].append(i)
        groups_of_counter[int(c)].add(g)
    mask = np.zeros(len(keys), bool)
    unmatched, ambiguous, matched = [], [], 0
    for kind, ident, r, j in entries:
        hit = by_group.get((ident, r, j), []) if kind == 'group' else by_counter.get((ident, r, j), [])
        if kind == 'counter' and len(groups_of_counter.get(ident, ())) > 1:
            ambiguous.append(dict(counter=ident, role=r, j=j, groups=sorted(groups_of_counter[ident])))
        if hit:
            matched += 1
            mask[hit] = True
        else:
            unmatched.append({kind: ident, 'role': r, 'j': j})
    info = dict(entries=len(entries), matched_entries=matched, excluded_items=int(mask.sum()),
                excluded_groups=int(len(np.unique(items['group'][mask]))), unmatched_entries=unmatched,
                ambiguous_entries=ambiguous,
                counter_rule='counter = the integer after the last ":" of the group id; a counter shared by '
                             'several groups (ambiguous) excludes the matching items of all of them')
    return mask, info


def mode_class_strata(inputs, items):
    """Per-item stratum: 'mode_0x5x' if >= 50% of the group's present role-1 frames (slots 1::4) carry a
    mode byte in 0x50..0x5F, else 'rest' (groups with no present role-1 frame are 'rest' and counted)."""
    modes = inputs['frames'][:, 1::4, 0]
    present = inputs['present'][:, 1::4].astype(bool)
    n_present = present.sum(axis=1)
    n_class = (((modes >= MODE_CLASS[0]) & (modes <= MODE_CLASS[1])) & present).sum(axis=1)
    in_class = (n_present > 0) & (n_class >= MODE_CLASS_SHARE*n_present)
    labels = np.where(in_class[items['group']], 'mode_0x5x', 'rest')
    target_groups = np.unique(items['group'])
    info = dict(stratum='mode-class', names=['mode_0x5x', 'rest'],
                definition=f'mode_0x5x: share of present role-1 frames (slots 1::4) whose mode byte is in '
                           f'0x{MODE_CLASS[0]:02X}..0x{MODE_CLASS[1]:02X} >= {MODE_CLASS_SHARE}; rest: all other groups',
                groups={'mode_0x5x': int(in_class[target_groups].sum()), 'rest': int((~in_class[target_groups]).sum())},
                items={'mode_0x5x': int((labels == 'mode_0x5x').sum()), 'rest': int((labels == 'rest').sum())},
                rest_groups_without_present_role1_frames=int((n_present[target_groups] == 0).sum()))
    return labels, info


# --------------------------------------------------------------------------- printed summary

def _compact_frozen(block):
    out = {}
    for t in map(str, sorted(PRECISION_TARGETS, reverse=True)):
        row = {}
        for unit in ('bytes', 'bits'):
            r = block.get(unit, {}).get('frozen', {}).get(t)
            if r is not None:
                row[unit] = {k: r[k] for k in ('threshold', 'called', 'correct', 'precision', 'cp95_lower',
                                               'bits_per_group', 'missing_excluded') if k in r}
        if row:
            out[t] = row
    return out


def _compact_block(block, frozen):
    if 'bytes' not in block:
        return dict(items=block.get('items', 0), provided=block.get('provided', 0), missing=block.get('missing', 0))
    entry = dict(items=block['items'], groups=block['groups'], provided=block['provided'], missing=block['missing'],
                 top1=block['bytes']['top1_accuracy'], mean_rank=block['bytes']['mean_rank'],
                 mean_log2_loss=block['bytes']['mean_log2_loss'])
    if frozen:
        entry['frozen'] = _compact_frozen(block)
    return entry


def brief_summary(report):
    """The printed one-line summary. With frozen thresholds the 'frozen' entries are the readout;
    oracle cuts on the scored set appear only under 'empirical'. Without frozen thresholds the legacy
    keys bits_per_group_98 / _995 (empirical) are kept for backward compatibility."""
    frozen = 'frozen_thresholds' in report
    out = dict(split=report['split'], task=report['task'], items=report['items'], groups=report['groups'])
    if frozen:
        ft = report['frozen_thresholds']
        out['readout'] = (f"frozen: thresholds from {ft['path']} ({ft.get('block', ft['key'])}); the 'frozen' "
                          f"entries are the readout, 'empirical' entries are oracle cuts on this set (not a readout)")
    else:
        out['readout'] = ('none: no --frozen-thresholds; every count below is an empirical (oracle) cut on this set, '
                          'not a registered readout')
    blocks = [('method', report['metrics'].get('method'))] + list(report['metrics'].get('baselines', {}).items())
    summary = {}
    for name, block in blocks:
        if not block or 'bytes' not in block:
            continue
        entry = _compact_block(block, frozen)
        if frozen:
            entry['frozen_thresholds_key'] = report['frozen_thresholds']['key']
        entry['empirical'] = dict(
            note='oracle cut chosen on this set; not a readout',
            bytes_called_995=block['bytes']['at_precision']['0.995']['called'],
            bits_per_group_98=block['bits']['at_precision']['0.98']['bits_per_group'],
            bits_per_group_995=block['bits']['at_precision']['0.995']['bits_per_group'])
        if not frozen:
            entry['bits_per_group_98'] = entry['empirical']['bits_per_group_98']
            entry['bits_per_group_995'] = entry['empirical']['bits_per_group_995']
        if 'strict_subset' in block:
            entry['strict_subset'] = _compact_block(block['strict_subset'], frozen)
        if 'exclude_items' in block:
            entry['exclude_items'] = dict(_compact_block(block['exclude_items'], frozen),
                                          excluded_items=block['exclude_items']['exclusion'].get('excluded_items'))
        if 'strata' in block:
            entry['strata'] = {k: _compact_block(b, frozen) for k, b in block['strata']['blocks'].items()}
        summary[name] = entry
    out['summary'] = summary
    out['warnings'] = list(report.get('warnings', []))
    return out


def save_predictions(path, items, P, method, split, task):
    np.savez_compressed(path, format=PREDICTION_FORMAT, method=method, split=split, task=task,
                        group=items['group_id'], role=items['role'].astype(np.int8),
                        j=items['j'].astype(np.int8), logp=np.log(np.maximum(P, 1e-300)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--truth', required=True, type=Path)
    ap.add_argument('--inputs', type=Path, help='default: the truth path with .truth.npz -> .inputs.npz')
    ap.add_argument('--predictions', type=Path, help='JSON or npz predictions; omit to score baselines only')
    ap.add_argument('--no-baselines', action='store_true', help='skip the uniform and mode-prior baselines')
    ap.add_argument('--prior-train', type=Path, nargs='+',
                    help='DEV label files for the mode prior (default: the dev captures in split.json)')
    ap.add_argument('--frozen-thresholds', type=Path,
                    help='metrics JSON from DEV whose thresholds are applied here, or a registered item-4 '
                         'thresholds file (format kcbs-catchup-B-thresholds/1, read from methods.<key>.primary.T)')
    ap.add_argument('--frozen-key', default='method',
                    help='which metrics block of --frozen-thresholds supplies them (e.g. baselines.mode_prior), '
                         'or the method name in an item-4 thresholds file (e.g. params)')
    ap.add_argument('--exclude-items', type=Path,
                    help='extra block "exclude_items": the main block without the listed items '
                         '(lines "counter role j" or "group_id role j", or JSON); the main block is unchanged')
    ap.add_argument('--stratum', choices=['mode-class'],
                    help='extra block "strata": mode-class = groups whose present role-1 mode bytes are >= 50%% '
                         'in 0x50-0x5F vs the rest (needs the inputs file); the main block is unchanged')
    ap.add_argument('--write-baseline-predictions', type=Path,
                    help='directory for <split>.<task>.<baseline>.npz prediction files')
    ap.add_argument('--out', required=True, type=Path)
    a = ap.parse_args()

    # Everything that can be checked without the truth is checked before the truth file is opened.
    sealed_name = a.truth.name.startswith(SEALED_PREFIXES)
    if sealed_name and not a.frozen_thresholds:
        raise SystemExit(f'{a.truth.name}: a sealed split is scored only with --frozen-thresholds (protocol rule 3)')
    frozen, frozen_info = load_frozen_thresholds(a.frozen_thresholds, a.frozen_key) if a.frozen_thresholds else (None, None)
    if sealed_name and frozen_info['absent']:
        raise SystemExit(f"{a.truth.name}: frozen thresholds missing for {', '.join(frozen_info['absent'])}; a sealed "
                         f"readout needs bytes and bits at every target")
    exclusions = read_exclude_items(a.exclude_items) if a.exclude_items else None

    truth = load_npz(a.truth)
    split, task = str(truth['split']), str(truth['task'])
    if split in SEALED_SPLITS and frozen is None:
        raise SystemExit(f'split {split!r} is sealed: it is scored only with --frozen-thresholds (protocol rule 3)')
    if split in SEALED_SPLITS and frozen_info['absent']:
        raise SystemExit(f"split {split!r} is sealed: frozen thresholds missing for {', '.join(frozen_info['absent'])}")
    items = truth_items(truth)
    report = dict(format=FORMAT, created=dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
                  truth=file_record(a.truth), split=split, task=task, items=int(len(items['value'])),
                  groups=int(len(np.unique(items['group']))), metrics={})
    warnings = []
    if frozen is not None:
        record = file_record(a.frozen_thresholds)
        in_sample = frozen_info.get('source_truth_sha256') == report['truth']['sha256']
        if in_sample and split in SEALED_SPLITS:
            raise SystemExit(f'--frozen-thresholds were fitted on this {split} truth file: refused (in-sample)')
        report['frozen_thresholds'] = dict(record, key=a.frozen_key, values=frozen_info['values'],
                                           **{k: v for k, v in frozen_info.items() if k not in ('key', 'values')},
                                           in_sample_on_scored_truth=in_sample)
        if in_sample:
            warnings.append('frozen thresholds were fitted on this same truth file (in-sample)')
        for k, label in (('absent', 'not supplied, no frozen row'), ('infinite', '+inf, nothing called'),
                         ('ignored', 'not a precision target, ignored')):
            if frozen_info[k]:
                warnings.append(f"frozen thresholds {label}: {', '.join(frozen_info[k])}")
        if frozen_info.get('source_was_frozen_readout'):
            warnings.append('the thresholds come from the at_precision (empirical) block of a run that was itself '
                            'scored with frozen thresholds')
    report['conventions'] = CONVENTIONS
    need_inputs = (not a.no_baselines) or a.stratum
    inputs = inputs_path = None
    if need_inputs:
        inputs_path = a.inputs or Path(str(a.truth).replace('.truth.npz', '.inputs.npz'))
        inputs = load_npz(inputs_path)
        if not np.array_equal(inputs['group_id'], truth['group_id']):
            raise SystemExit('inputs and truth list different groups')
        report['inputs'] = file_record(inputs_path)
    extra = {}
    if exclusions is not None:
        entries, duplicates = exclusions
        mask, info = match_exclusions(entries, items)
        extra.update(exclude=mask, exclude_info=dict(file_record(a.exclude_items), duplicate_entries=duplicates, **info))
        report['exclude_items'] = extra['exclude_info']
        if info['unmatched_entries']:
            warnings.append(f"--exclude-items: {len(info['unmatched_entries'])} of {info['entries']} entries match no "
                            f"target item")
        if info['ambiguous_entries']:
            warnings.append(f"--exclude-items: {len(info['ambiguous_entries'])} counter entries match several groups")
    if a.stratum == 'mode-class':
        labels, info = mode_class_strata(inputs, items)
        extra.update(stratum=labels, stratum_info=info)
        report['stratum'] = info
    if a.predictions:
        table, meta = read_predictions(a.predictions)
        for key in ('split', 'task'):
            if key in meta and meta[key] != report[key]:
                raise SystemExit(f'predictions are for {key} {meta[key]!r}, truth is {report[key]!r}')
            if key not in meta:
                warnings.append(f'the predictions file declares no {key}')
        P, provided, unused = align(table, items)
        report['predictions'] = dict(file_record(a.predictions), method=meta.get('method'),
                                     provided=int(provided.sum()), missing=int((~provided).sum()),
                                     unused_entries=unused)
        if unused:
            report['predictions']['unused_examples'] = unused_examples(table, items)
            warnings.append(f'{unused} prediction entries match no target item')
        if not provided.all():
            warnings.append(f'{int((~provided).sum())} of {len(provided)} target items have no prediction '
                            f'(abstentions: uniform, never called)')
        report['metrics']['method'] = evaluate(P, items, frozen, provided, extra)
    if not a.no_baselines:
        prior = ModePrior.fit(a.prior_train or default_prior_files())
        Pu = uniform_probs(len(items['value']))
        Pp, held_out = prior.predict(inputs, items)
        report['prior'] = dict(training=prior.sources, alpha=PRIOR_ALPHA, modes_seen=int((prior.total.sum(axis=(1, 2)) > 0).sum()),
                               held_out_captures=held_out,
                               note='trained on DEV labelled role-0 plaintext only; items from a training '
                                    'capture are scored with that capture left out')
        report['metrics']['baselines'] = dict(uniform=evaluate(Pu, items, frozen, extra=extra),
                                              mode_prior=evaluate(Pp, items, frozen, extra=extra))
        if frozen is not None:
            warnings.append(f'baseline frozen rows use the thresholds of {a.frozen_key!r}, not their own')
        if a.write_baseline_predictions:
            a.write_baseline_predictions.mkdir(parents=True, exist_ok=True)
            for name, P in (('uniform', Pu), ('mode_prior', Pp)):
                save_predictions(a.write_baseline_predictions/f'{split}.{task}.{name}.npz', items, P, name, split, task)
    report['warnings'] = warnings
    report['readout'] = ('frozen: metrics.<block>.bytes|bits.frozen rows (and their per_role_j / per_capture / '
                         'strict_subset / extra-block copies) are the readout' if frozen is not None else
                         'none: no frozen thresholds were supplied; at_precision entries are empirical oracle cuts')
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps(brief_summary(report), allow_nan=False))


if __name__ == '__main__':
    main()
