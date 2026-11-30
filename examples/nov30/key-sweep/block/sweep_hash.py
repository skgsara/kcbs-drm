"""Hash, HMAC and RC4 constructions over the March screening set.

    python sweep_hash.py hash|hmac|rc4|controls [OUT.json]

  hash   ks = first or last 16 bytes of H(salt || enc(c)) or H(enc(c) || salt), salt in {none} + every raw dictionary
         seed; H in MD5, SHA-1, SHA-2 (224/256/384/512/512-224/512-256), SHA-3, SM3, BLAKE2b-256/384/512, BLAKE2s-256,
         SHAKE128/256; enc over common.message_encodings().
  hmac   ks = first or last 16 bytes of HMAC-{MD5,SHA1,SHA256,SM3}(K, enc(c)) for dictionary keys K.
  rc4    ks = RC4(key(c)) keystream after dropping 0/256/768/1024/3072 bytes, at offset 0 and 44 after the drop,
         key(c) = dict || enc(c), enc(c) || dict (WEP IV||key), dict XOR enc(c) at the start or at the end
         (DMR basic-privacy style), enc in {u32be, u32le, u24be, u24le, ASCII decimal}.
"""
import hashlib
import hmac
import sys
import time

import numpy as np

import common as C
import prims


def hmac_keys():
    ks = dict(C.raw_keys(1, 64))
    for L in (16, 32):
        ks.update({f'{k}({L})': v for k, v in C.dictionary_keys(L).items()})
    seen, out = set(), {}
    for k, v in ks.items():
        canon = v.rstrip(b'\0') if len(v) <= 64 else v     # HMAC zero-pads keys shorter than the block
        if canon not in seen:
            seen.add(canon)
            out[k] = v
    return out


def rc4_keys():
    ks = dict(C.raw_keys(1, 64))
    for L in (5, 13, 16):
        ks.update({f'{k}({L})': v for k, v in C.dictionary_keys(L).items()})
    seen, out = set(), {}
    for k, v in ks.items():
        if v not in seen:
            seen.add(v)
            out[k] = v
    return out


def salts():
    s = {'nosalt': None}
    for name, v in C.seeds().items():
        s[f'prefix:{name}'] = ('p', v)
        s[f'suffix:{name}'] = ('s', v)
    return s


def run_hash(rec, names, counters, log=print):
    encs = C.message_encodings()
    S = salts()
    for hname in names:
        fn = prims.HASHES[hname]
        t = time.time()
        nh = 0
        for ename, ef in encs.items():
            msgs = [ef(int(c)) for c in counters]
            labels, preds = [], []
            for sname, sv in S.items():
                if sv is None:
                    mm = msgs
                elif sv[0] == 'p':
                    mm = [sv[1] + m for m in msgs]
                else:
                    mm = [m + sv[1] for m in msgs]
                dig = np.frombuffer(b''.join(fn(m) for m in mm), np.uint8).reshape(len(mm), -1)
                preds.append(dig[:, :16])
                labels.append(f'{hname}|{ename}|{sname}|first16')
                if dig.shape[1] > 16:
                    preds.append(dig[:, -16:])
                    labels.append(f'{hname}|{ename}|{sname}|last16')
            rec.add(f'hash:{hname}', labels, np.stack(preds))
            nh += len(labels)
        log(f'{hname}: {nh} hypotheses {time.time() - t:.1f}s')


def run_hmac(rec, names, counters, keys=None, log=print):
    encs = C.message_encodings()
    keys = keys or hmac_keys()
    for hname in names:
        dig_name = hname.split('-')[1]
        t = time.time()
        nh = 0
        for ename, ef in encs.items():
            msgs = [ef(int(c)) for c in counters]
            labels, preds = [], []
            for kname, k in keys.items():
                dig = np.frombuffer(b''.join(hmac.digest(k, m, dig_name) for m in msgs), np.uint8).reshape(len(msgs), -1)
                preds.append(dig[:, :16])
                labels.append(f'{hname}|{kname}|{ename}|first16')
                if dig.shape[1] > 16:
                    preds.append(dig[:, -16:])
                    labels.append(f'{hname}|{kname}|{ename}|last16')
            rec.add(f'hmac:{hname}', labels, np.stack(preds))
            nh += len(labels)
        log(f'{hname}: {len(keys)} keys, {nh} hypotheses {time.time() - t:.1f}s')


RC4_ENCS = {'u32be': lambda c: int(c).to_bytes(4, 'big'), 'u32le': lambda c: int(c).to_bytes(4, 'little'),
            'u24be': lambda c: (int(c) & 0xFFFFFF).to_bytes(3, 'big'), 'u24le': lambda c: (int(c) & 0xFFFFFF).to_bytes(3, 'little'),
            'dec': lambda c: str(int(c)).encode()}
DROPS = (0, 256, 768, 1024, 3072)
OFF_PAIRS = [(d, a) for d in DROPS for a in (0, 44)]
OFFS = [d + a for d, a in OFF_PAIRS]


def rc4_key_forms(dkey, e):
    forms = {'dict||enc': lambda: dkey + e, 'enc||dict': lambda: e + dkey}
    if len(dkey) >= len(e):
        forms['dict^enc@start'] = lambda: bytes(a ^ b for a, b in zip(dkey, e + bytes(len(dkey) - len(e))))
        forms['dict^enc@end'] = lambda: bytes(a ^ b for a, b in zip(dkey, bytes(len(dkey) - len(e)) + e))
    return forms


def run_rc4(rec, counters, keys=None, log=print):
    keys = keys or rc4_keys()
    t = time.time()
    nh = 0
    encoded = {en: [f(c) for c in counters] for en, f in RC4_ENCS.items()}
    for kname, dkey in keys.items():
        labels, preds = [], []
        for en, es in encoded.items():
            for fname in rc4_key_forms(dkey, es[0]):
                K = np.array([np.frombuffer(rc4_key_forms(dkey, e)[fname](), np.uint8) for e in es])
                if K.shape[1] > 256:
                    continue
                out = prims.rc4_extract(K, OFFS)            # (N, len(OFFS), 16)
                for j, (dr, a) in enumerate(OFF_PAIRS):
                    preds.append(out[:, j])
                    labels.append(f'RC4|{fname}|{en}|{kname}|drop{dr}+{a}')
        rec.add('rc4', labels, np.stack(preds))
        nh += len(labels)
    log(f'rc4: {len(keys)} dictionary keys, {nh} hypotheses {time.time() - t:.1f}s')


def planted(counters):
    out = {}
    out['sha3_256|dec(c+1)|prefix:"Pyongyang"|last16'] = ('hash', 'sha3_256', np.array(
        [np.frombuffer(hashlib.sha3_256(b'Pyongyang' + str(int(c) + 1).encode()).digest()[-16:], np.uint8) for c in counters]))
    k = hashlib.md5(b'A00002').digest()
    out['hmac-sm3|"A00002"/md5(16)|u64be|first16'] = ('hmac', 'hmac-sm3', np.array(
        [np.frombuffer(hmac.new(k, int(c).to_bytes(8, 'big'), 'sm3').digest()[:16], np.uint8) for c in counters]))
    rows = []
    for c in counters:
        s = prims.arc4_stream((int(c) & 0xFFFFFF).to_bytes(3, 'big') + b'KCBS' + bytes(9), 4000)
        rows.append(np.frombuffer(s[768 + 44:768 + 60], np.uint8))
    out['RC4|enc||dict|u24be|"KCBS"/zpad(13)|drop768+44'] = ('rc4', None, np.array(rows))
    return out


def run_controls(counters, log=print):
    res = {}
    for label, (kind, name, truth) in planted(counters).items():
        rec = C.Recorder(truth, C.derangement(len(counters)))
        if kind == 'hash':
            run_hash(rec, [name], counters, log=lambda *a: None)
        elif kind == 'hmac':
            run_hmac(rec, [name], counters, log=lambda *a: None)
        else:
            run_rc4(rec, counters, log=lambda *a: None)
        s = rec.summary(family_size=rec.n)
        top = s['true_strongest'][0]
        res[label] = dict(hypotheses_in_planted_run=rec.n, top=top, neg_strongest=s['neg_strongest'][0],
                          match_score_top=s['true_strongest_match_score'][:1])
        log(f'planted {label}: top={top["label"]} exact16={top["exact16"]} p_bonf={top["p_bonferroni"]:.3g} '
            f'neg_p_bonf={s["neg_strongest"][0]["p_bonferroni"]:.3g}')
    return res


def main(mode, out=None):
    d = C.load()
    counters, ks = d['counter'], d['ks']
    t0 = time.time()
    if mode == 'controls':
        C.dump(run_controls(counters), out or C.OUT / 'controls_hash.json')
        return
    rec = C.Recorder(ks, C.derangement(len(counters)))
    if mode == 'hash':
        run_hash(rec, list(prims.HASHES), counters)
    elif mode == 'hmac':
        run_hmac(rec, list(prims.HMACS), counters)
    elif mode == 'rc4':
        run_rc4(rec, counters)
    s = rec.summary(family_size=rec.n)
    s['seconds'] = time.time() - t0
    s['best_true_raw'] = rec.best['true']
    s['best_neg_raw'] = rec.best['neg']
    C.dump(s, out or C.OUT / f'sweep_{mode}.json')
    np.savez_compressed(C.OUT / f'best_{mode}.npz', **{f'{i}': v for i, v in enumerate(rec.preds_of_best.values())},
                        labels=np.array([f'{k[0]}||{k[1]}' for k in rec.preds_of_best]))
    print(mode, 'hypotheses', rec.n, 'min p true', s['true_strongest'][0]['p_raw'], 'exact rows', len(s['true_exact']),
          'seconds', round(s['seconds']))


if __name__ == '__main__':
    main(*sys.argv[1:])
