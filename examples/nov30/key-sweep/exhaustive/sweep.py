"""Forward role of the exhaustive family: key = 32-bit integer k under a key set, plaintext = the group counter.

    python3 sweep.py run CIPHER KEYSET        full 2^32 run on the first two (consecutive) March groups
    python3 sweep.py control CIPHER KEYSET    2^24-key window with planted real-form keys, a planted unknown-nonce
                                              pair and a planted key paired with a deranged counter
Outputs go to work/key-sweep/exhaustive/runs/<mode>_<cipher>_<keyset>.{log,json}.

Targets of a full run (exh.c computes D_K(y) and E_K(y) for every key, see its header):
  real{0,1}_{id,bsw[,rev]}   ks of March groups c0 and c0+1 under the output extraction id (as is), bsw (bytes of
                             each 32-bit word reversed: SM4/AES with little-endian word I/O) and, for AES, rev (whole
                             block reversed: 128-bit little-endian I/O). Counter forms of c and of a deranged counter
                             are compared exactly whenever a block has >= 9 bytes 0x00 (or 0xFF).
  planted{E,D} (AES only)    ks = E_K(form(c0)) / D_K(form(c0)) for a random key of the key set: positive control over
                             the full range (for SM4 this runs in `control`, which uses the identical code path)
  ppt*                       free full-range positive control: a planted plaintext pt = D_K(y) or E_K(y) for a random
                             key index, on every real target
Any line on a real target (STRUCT, HIT, CONSIST) is re-checked with the library cipher on all 865 March groups and
scored with match.score.
"""
import re
import subprocess
import sys
import time

import numpy as np

import lib

N32 = 1 << 32
RUNS = lib.OUT / 'runs'
RUNS.mkdir(exist_ok=True)
CIPHERS = ['aes', 'sm4']


def rng_for(mode, cipher, keyset):
    return np.random.default_rng([lib.SEED, ['run', 'control'].index(mode), CIPHERS.index(cipher), lib.KEYSETS.index(keyset)])


def march():
    d = lib.load_capture('march16-idle')
    c = d['counter']
    assert len(c) == 865 and c[1] == c[0] + 1
    perm = lib.derangement(len(c), lib.SEED + 1)
    return d, perm


def exh(cipher, keyset, lo, hi, specs, log):
    cmd = ['nice', '-n', '5', str(lib.EXH), 'run', cipher, keyset, str(lo), str(hi), '2'] + specs
    t0 = time.time()
    with open(log, 'w') as f, open(str(log) + '.progress', 'w') as fe:
        r = subprocess.run(cmd, stdout=f, stderr=fe, text=True)
    lines = open(log).read().splitlines()
    return r.returncode, lines, time.time() - t0, cmd


def parse(lines):
    out = dict(struct=[], hit=[], neg=[], consist=[], ppt=[], maxstruct=[], maxconsist=[], done=None, start=None)
    for ln in lines:
        p = ln.split()
        if not p:
            continue
        if p[0] == 'STRUCT':
            out['struct'].append(dict(cipher=p[1], keyset=p[2], idx=int(p[3]), key=p[4], target=p[5], dir=p[6], block=p[7],
                                      zeros=int(p[8].split('=')[1]), ffs=int(p[9].split('=')[1])))
        elif p[0] in ('HIT', 'NEG'):
            out[p[0].lower()].append(dict(cipher=p[1], keyset=p[2], idx=int(p[3]), key=p[4], target=p[5], dir=p[6], form=p[7]))
        elif p[0] == 'CONSIST':
            out['consist'].append(dict(cipher=p[1], keyset=p[2], idx=int(p[3]), key=p[4], ti=p[5], tj=p[6], dir=p[7],
                                       bi=p[8], bj=p[9], eq=int(p[10].split('=')[1])))
        elif p[0] == 'PPT':
            out['ppt'].append(dict(cipher=p[1], keyset=p[2], idx=int(p[3]), key=p[4], label=p[5], dir=p[6]))
        elif p[0] == 'MAXSTRUCT':
            out['maxstruct'].append(dict(target=p[1], dir=p[2], max=int(p[3]), idx=int(p[4])))
        elif p[0] == 'MAXCONSIST':
            out['maxconsist'].append(dict(ti=p[1], tj=p[2], dir=p[3], max=int(p[4]), idx=int(p[5])))
        elif p[0] == 'DONE':
            out['done'] = dict(lo=int(p[3]), hi=int(p[4]), keys=int(p[5].split('=')[1]), seconds=float(p[6].split('=')[1]))
        elif p[0] == 'START':
            out['start'] = ln
    return out


def tspec(label, y, c, cd):
    return f'T:{label}:{bytes(y).hex()}:{int(c)}:{int(cd)}'


def confirm(cipher, keyset, idx, ext, d, perm):
    """Re-check a candidate key on every March group with the library cipher; score the best counter form."""
    key = lib.key_bytes(keyset, idx)
    c, ks = d['counter'], d['ks']
    res = dict(key=key.hex(), key_ints=lib.key_ints(keyset, idx), extraction=ext, dirs={})
    for dr in ('E', 'D'):
        blocks = [lib.ecb(cipher, key, lib.EXTRACTIONS[ext](ks[r].tobytes()), dec=dr == 'E') for r in range(len(c))]
        zeros = [max(b.count(0), b.count(255)) for b in blocks]
        best = None
        for f in lib.FORMS:
            pred = np.array([np.frombuffer(lib.EXTRACTIONS[ext](lib.ecb(cipher, key, lib.form_block(c[r], f), dec=dr == 'D')),
                                           np.uint8) for r in range(len(c))])
            s = lib.match.score(pred, ks, family_size=1)
            if best is None or s['exact16'] > best['score']['exact16'] or \
                    s['strongest']['p_raw'] < best['score']['strongest']['p_raw']:
                best = dict(form=f, score=s)
        res['dirs'][dr] = dict(groups_with_ge9_struct=int(sum(z >= 9 for z in zeros)), max_struct=int(max(zeros)),
                               best_form=best)
    return res


def run(cipher, keyset, test_hi=None):
    """test_hi: smoke test on [0, test_hi) with planted indices inside it (output named smoke_*)"""
    d, perm = march()
    c, ks = d['counter'], d['ks']
    rng = rng_for('run', cipher, keyset)
    c0, c1, cd0, cd1 = int(c[0]), int(c[1]), int(c[perm[0]]), int(c[perm[1]])
    exts = ['id', 'bsw', 'rev'] if cipher == 'aes' else ['id', 'bsw']
    targets, specs, cons = [], [], []
    for e in exts:
        for r, (cc, cd) in enumerate(((c0, cd0), (c1, cd1))):
            y = lib.EXTRACTIONS[e](ks[r].tobytes())
            targets.append(dict(label=f'real{r}_{e}', ext=e, row=r, c=cc, cder=cd, y=y.hex()))
        cons.append((len(targets) - 2, len(targets) - 1))
    planted = []
    if cipher == 'aes':
        for dr in ('E', 'D'):
            i = int(rng.integers(0, test_hi or N32))
            f = lib.REGISTERED_FORMS[int(rng.integers(len(lib.REGISTERED_FORMS)))]
            y = lib.ecb(cipher, lib.key_bytes(keyset, i), lib.form_block(c0, f), dec=dr == 'D')
            targets.append(dict(label=f'planted{dr}', ext='id', row=None, c=c0, cder=cd0, y=y.hex()))
            planted.append(dict(label=f'planted{dr}', dir=dr, idx=i, key=lib.key_bytes(keyset, i).hex(), form=f, counter=c0))
    ppts = []
    for t, tg in enumerate(targets):
        if not tg['label'].startswith('real'):
            continue
        dr = 'ED'[t % 2]
        i = int(rng.integers(0, test_hi or N32))
        pt = lib.ecb(cipher, lib.key_bytes(keyset, i), bytes.fromhex(tg['y']), dec=dr == 'E')
        ppts.append(dict(label=f'ppt{t}{dr}', t=t, dir=dr, idx=i, pt=pt.hex()))
    specs = [tspec(t['label'], bytes.fromhex(t['y']), t['c'], t['cder']) for t in targets]
    specs += [f'C:{i}:{j}' for i, j in cons]
    specs += [f"P:{p['label']}:{p['t']}:{p['dir']}:{p['pt']}" for p in ppts]
    tag = 'smoke' if test_hi else 'run'
    HI = test_hi or N32
    log = RUNS / f'{tag}_{cipher}_{keyset}.log'
    rc, lines, wall, cmd = exh(cipher, keyset, 0, HI, specs, log)
    o = parse(lines)
    res = dict(mode='run', cipher=cipher, keyset=keyset, nominal_encodings=lib.REGISTERED_KEYSETS.get(keyset, [keyset]),
               returncode=rc, wall_seconds=wall, cmd=cmd, exh_sha256=lib.sha256(lib.EXH), counters=dict(c0=c0, c1=c1, cder0=cd0, cder1=cd1),
               targets=targets, cons=cons, planted=planted, ppts=ppts, done=o['done'], maxstruct=o['maxstruct'],
               maxconsist=o['maxconsist'])
    res['complete'] = bool(rc == 0 and o['done'] and o['done']['keys'] == HI)
    res['range'] = [0, HI]
    # positive controls
    res['planted_found'] = {p['label']: any(h['target'] == p['label'] and h['idx'] == p['idx'] and h['dir'] == p['dir']
                                            and h['form'] == p['form'] for h in o['hit']) for p in planted}
    res['ppt_found'] = {p['label']: any(q['label'] == p['label'] and q['idx'] == p['idx'] for q in o['ppt']) for p in ppts}
    # unexpected lines
    planted_idx = {(p['label'], p['idx']) for p in planted}
    res['negatives'] = [h for h in o['neg'] if h['target'].startswith('real')]
    res['real_lines'] = dict(struct=[s for s in o['struct'] if s['target'].startswith('real')],
                             hit=[h for h in o['hit'] if h['target'].startswith('real')],
                             consist=o['consist'])
    res['unexpected_planted_lines'] = [s for s in o['struct'] if s['target'].startswith('planted')
                                       and (s['target'], s['idx']) not in planted_idx]
    res['ppt_spurious'] = [q for q in o['ppt'] if not any(q['label'] == p['label'] and q['idx'] == p['idx'] for p in ppts)]
    # confirmation of anything on a real target
    conf = []
    for s in res['real_lines']['struct'] + res['real_lines']['hit']:
        ext = s['target'].split('_')[1]
        conf.append(dict(line=s, confirm=confirm(cipher, keyset, s['idx'], ext, d, perm)))
    for s in res['real_lines']['consist']:
        ext = s['ti'].split('_')[1]
        conf.append(dict(line=s, confirm=confirm(cipher, keyset, s['idx'], ext, d, perm)))
    res['confirmations'] = conf
    nreal = sum(t['label'].startswith('real') for t in targets)
    res['tuples'] = dict(keys=HI, forms=len(lib.FORMS), registered_forms=len(lib.REGISTERED_FORMS), dirs=2, extractions=len(exts),
                         exact_form_tuples=HI * len(lib.FORMS) * 2 * len(exts),
                         registered_form_tuples=HI * len(lib.REGISTERED_FORMS) * 2 * len(exts),
                         blocks_struct_tested=HI * nreal * 2, blocks_consist_tested=HI * len(cons) * 2)
    res['ok'] = res['complete'] and all(res['planted_found'].values()) and all(res['ppt_found'].values()) \
        and not res['negatives'] and not res['unexpected_planted_lines'] and not res['ppt_spurious']
    lib.dump(res, RUNS / f'{tag}_{cipher}_{keyset}.json')
    print(f"{cipher} {keyset}: complete={res['complete']} planted={res['planted_found']} ppt={res['ppt_found']} "
          f"real struct/hit/consist={len(res['real_lines']['struct'])}/{len(res['real_lines']['hit'])}/{len(res['real_lines']['consist'])} "
          f"neg={len(res['negatives'])} wall={wall:.0f}s ok={res['ok']}")
    return res


def control(cipher, keyset):
    """2^24-key window: planted real-form keys (E and D), a planted key paired with a deranged counter (must give NEG,
    never HIT), and planted unknown-nonce pairs for the consistency test (E and D)."""
    d, perm = march()
    c = d['counter']
    rng = rng_for('control', cipher, keyset)
    c0, c1, cd0 = int(c[0]), int(c[1]), int(c[perm[0]])
    W = 1 << 24
    lo = int(rng.integers(0, N32 // W)) * W
    hi = lo + W
    pick = lambda: lo + int(rng.integers(0, W))  # noqa: E731
    form = lambda: lib.REGISTERED_FORMS[int(rng.integers(len(lib.REGISTERED_FORMS)))]  # noqa: E731
    K = lambda i: lib.key_bytes(keyset, i)  # noqa: E731
    targets, expect = [], []
    iE, fE = pick(), form()
    yE = lib.ecb(cipher, K(iE), lib.form_block(c0, fE))
    targets.append(('plantedE', yE, c0, cd0)); expect.append(('HIT', 'plantedE', iE, 'E', fE))
    iD, fD = pick(), form()
    yD = lib.ecb(cipher, K(iD), lib.form_block(c0, fD), dec=True)
    targets.append(('plantedD', yD, c0, cd0)); expect.append(('HIT', 'plantedD', iD, 'D', fD))
    # derangement negative on a planted key: the same block, but the program is told a deranged counter
    targets.append(('plantedE_deranged', yE, cd0, c0)); expect.append(('NEG', 'plantedE_deranged', iE, 'E', fE))
    # unknown fixed nonce N: ks(c) = E_K(N xor be12(c)) for two consecutive groups (E), and D with le0
    iC, N = pick(), rng.integers(0, 256, 16, dtype=np.uint8).tobytes()
    x = lambda a, b: bytes(p ^ q for p, q in zip(a, b))  # noqa: E731
    targets.append(('nonceE0', lib.ecb(cipher, K(iC), x(N, lib.form_block(c0, 'be12'))), c0, cd0))
    targets.append(('nonceE1', lib.ecb(cipher, K(iC), x(N, lib.form_block(c1, 'be12'))), c1, cd0))
    iC2, N2 = pick(), rng.integers(0, 256, 16, dtype=np.uint8).tobytes()
    targets.append(('nonceD0', lib.ecb(cipher, K(iC2), x(N2, lib.form_block(c0, 'le0')), dec=True), c0, cd0))
    targets.append(('nonceD1', lib.ecb(cipher, K(iC2), x(N2, lib.form_block(c1, 'le0')), dec=True), c1, cd0))
    expect.append(('CONSIST', 'nonceE0', iC, 'E', None)); expect.append(('CONSIST', 'nonceD0', iC2, 'D', None))
    specs = [tspec(*t) for t in targets] + ['C:3:4', 'C:5:6']
    log = RUNS / f'control_{cipher}_{keyset}.log'
    rc, lines, wall, cmd = exh(cipher, keyset, lo, hi, specs, log)
    o = parse(lines)
    found = []
    for kind, label, idx, dr, f in expect:
        if kind == 'HIT':
            ok = any(h['target'] == label and h['idx'] == idx and h['dir'] == dr and h['form'] == f for h in o['hit'])
        elif kind == 'NEG':
            ok = any(h['target'] == label and h['idx'] == idx and h['dir'] == dr and h['form'] == f for h in o['neg']) and \
                not any(h['target'] == label for h in o['hit'])
        else:
            ok = any(h['ti'] == label and h['idx'] == idx and h['dir'] == dr and h['eq'] >= 14 for h in o['consist'])
        found.append(dict(kind=kind, label=label, idx=idx, dir=dr, form=f, key=K(idx).hex(), found=bool(ok)))
    expected_idx = {e[2] for e in expect}
    spurious = [s for s in o['struct'] + o['hit'] + o['consist'] if s['idx'] not in expected_idx]
    res = dict(mode='control', cipher=cipher, keyset=keyset, lo=lo, hi=hi, returncode=rc, wall_seconds=wall, cmd=cmd,
               done=o['done'], expectations=found, spurious=spurious,
               complete=bool(rc == 0 and o['done'] and o['done']['keys'] == W))
    res['ok'] = res['complete'] and all(e['found'] for e in found) and not spurious
    # match.score positive / derangement negative for the planted E key over all March counters
    key = K(iE)
    pred = np.array([np.frombuffer(lib.ecb(cipher, key, lib.form_block(cc, fE)), np.uint8) for cc in c])
    pred_der = np.array([np.frombuffer(lib.ecb(cipher, key, lib.form_block(cc, fE)), np.uint8) for cc in c[perm]])
    res['match_score'] = dict(planted_vs_planted=lib.match.score(pred, pred, 1),
                              planted_deranged_counters=lib.match.score(pred_der, pred, 1),
                              planted_vs_real_keys=lib.match.score(pred, d['ks'], 1))
    res['ok'] = res['ok'] and res['match_score']['planted_vs_planted']['flag'] and \
        not res['match_score']['planted_deranged_counters']['flag'] and not res['match_score']['planted_vs_real_keys']['flag']
    lib.dump(res, RUNS / f'control_{cipher}_{keyset}.json')
    print(f"control {cipher} {keyset} [{lo},{hi}): " + ', '.join(f"{e['kind']}:{e['label']}={e['found']}" for e in found)
          + f" spurious={len(spurious)} ok={res['ok']} wall={wall:.0f}s")
    return res


if __name__ == '__main__':
    mode, cipher, keyset = sys.argv[1:4]
    assert cipher in CIPHERS and keyset in lib.KEYSETS
    if mode == 'smoke':
        r = run(cipher, keyset, test_hi=1 << 22)
    else:
        r = {'run': run, 'control': control}[mode](cipher, keyset)
    sys.exit(0 if r['ok'] else 1)
