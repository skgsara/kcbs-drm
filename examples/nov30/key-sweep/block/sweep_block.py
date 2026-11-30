"""Block-cipher constructions over the March screening set.

    python sweep_block.py dict16|dict8|keyfc|controls [OUT.json]

  dict16 / dict8   ks = X_K(enc(i)) stream forms for every dictionary key K of every 16-byte / 8-byte cipher config:
                   X in {E, D}; 16-byte: block index c, c-1, c+1, 2c, 3c (48 bytes/group), 4c, CTR at byte offset 44c;
                   8-byte: stream byte offset 8c (blocks c, c+1), 16c (2c, 2c+1), 48c, 64c, 44c, and the chain
                   X(b(c)) || X(X(b(c))).
  keyfc            ks = X_{k(c)}(P) for counter-derived keys k(c) and constant plaintexts P (8-byte ciphers: ECB of a
                   16-byte constant, CTR from block 0, and the chain X(P) || X(X(P))).
  controls         planted keys from each construction (must be found exactly) and a planted near miss.

Every prediction stack is scored against the true March keys and against the same keys under a counter
derangement (negative control) by common.Recorder.
"""
import sys
import time

import numpy as np

import common as C
import prims

CIPHERS = prims.ciphers()
DICT16 = ['AES-128', 'AES-192', 'AES-256', 'SM4', 'SEED', 'Camellia-128', 'Camellia-192', 'Camellia-256', 'Kuznyechik']
DICT8 = [k for k, v in CIPHERS.items() if v.bs == 8]


def keys_for(name):
    c = CIPHERS[name]
    if c.keylen is None:
        lo, hi = prims.RAW_RANGE[name]
        return C.raw_keys(lo, hi)
    return C.dictionary_keys(c.keylen)


# ----------------------------------------------------------------------------- stream forms
def stream_forms(bs):
    if bs == 16:
        return {'c': lambda c: 16 * c, 'c-1': lambda c: 16 * (c - 1), 'c+1': lambda c: 16 * (c + 1), '2c': lambda c: 32 * c,
                '3c': lambda c: 48 * c, '4c': lambda c: 64 * c, 'ctr44c': lambda c: 44 * c}
    return {'off8c(c,c+1)': lambda c: 8 * c, 'off16c(2c,2c+1)': lambda c: 16 * c, 'off48c': lambda c: 48 * c,
            'off64c': lambda c: 64 * c, 'off44c': lambda c: 44 * c}


def plan(counters, bs):
    """Block-index columns needed by all stream forms, and per form (columns, byte offset within the first block)."""
    cols, forms = [], {}
    for name, off in stream_forms(bs).items():
        o = off(counters)
        first, r = o // bs, o % bs
        nb = 1 + (int(r.max()) + 15) // bs
        ids = []
        for j in range(nb):
            arr = first + j
            for k, a in enumerate(cols):
                if np.array_equal(a, arr):
                    ids.append(k)
                    break
            else:
                cols.append(arr)
                ids.append(len(cols) - 1)
        forms[name] = (ids, r)
    return np.stack(cols, 1), forms


def block_dict_preds(cipher, key, counters, encs, idx, forms):
    """-> labels, (H, N, 16) predictions for one cipher/key over all encodings, directions and forms."""
    bs = cipher.bs
    N, K = idx.shape
    names = list(encs)
    pt = np.concatenate([encs[e](idx.ravel()) for e in names])          # (E*N*K, bs)
    labels, preds = [], []
    base = np.arange(N)[:, None]
    for d, dec in (('E', False), ('D', True)):
        out = np.frombuffer(cipher.ecb(key, pt.tobytes(), dec), np.uint8).reshape(len(names), N, K, bs)
        for ei, e in enumerate(names):
            for fname, (ids, r) in forms.items():
                stream = out[ei][:, ids, :].reshape(N, -1)
                preds.append(stream[base, r[:, None] + np.arange(16)])
                labels.append(f'{e}|{d}|{fname}')
        if bs == 8:   # chain X(b(c)) || X(X(b(c)))
            col_c = next(k for k in range(K) if np.array_equal(idx[:, k], counters))
            first = out[:, :, col_c, :]                                       # (E, N, 8)
            second = np.frombuffer(cipher.ecb(key, first.tobytes(), dec), np.uint8).reshape(len(names), N, 8)
            for ei, e in enumerate(names):
                preds.append(np.concatenate([first[ei], second[ei]], 1))
                labels.append(f'{e}|{d}|chain')
    return labels, np.stack(preds)


def run_dict(rec, names, counters, log=print):
    for name in names:
        cipher = CIPHERS[name]
        encs = C.block_encodings(cipher.bs)
        idx, forms = plan(counters, cipher.bs)
        t = time.time()
        keys = keys_for(name)
        for kname, key in keys.items():
            labels, P = block_dict_preds(cipher, key, counters, encs, idx, forms)
            rec.add(f'dict:{name}', [f'{name}|{kname}|{lab}' for lab in labels], P)
        log(f'{name}: {len(keys)} keys x {len(labels)} = {len(keys) * len(labels)} hypotheses, {time.time() - t:.1f}s')


# ----------------------------------------------------------------------------- key = f(counter)
def key_encodings(L):
    E = {}
    offs = sorted({o for o in (0, 4, 8, 12, L - 4) if 0 <= o <= L - 4} | ({1} if L == 5 else set()))
    for fill, fb in (('00', 0), ('FF', 255)):
        for off in offs:
            for en in ('be', 'le'):
                def f(c, off=off, en=en, fb=fb):
                    out = np.full((len(c), L), fb, np.uint8)
                    out[:, off:off + 4] = C._int_bytes(np.asarray(c) & 0xFFFFFFFF, 4, en)
                    return out
                E[f'k:u32{en}@{off}/{fill}'] = f
    for en in ('be', 'le'):
        E[f'k:rep{en}'] = lambda c, en=en: np.tile(C._int_bytes(np.asarray(c) & 0xFFFFFFFF, 4, en), (1, L // 4 + 1))[:, :L]
    E['k:dec/right0'] = lambda c: C._ascii([str(int(x)).encode() for x in c], L, 'right', b'0')
    E['k:dec/leftnul'] = lambda c: C._ascii([str(int(x)).encode() for x in c], L, 'left', b'\0')
    E['k:hex8u/leftnul'] = lambda c: C._ascii([b'%08X' % int(x) for x in c], L, 'left', b'\0')
    E['k:hexU/right0'] = lambda c: C._ascii([b'%X' % int(x) for x in c], L, 'right', b'0')
    return C.dedupe_encodings(E)


def keyfc_layout(bs):
    """Per-row constant data and how to cut predictions from the ECB output."""
    p16 = C.plaintext_constants(16)
    if bs == 16:
        data = b''.join(p16.values())
        cuts = [(f'P={k}', slice(16 * i, 16 * i + 16)) for i, k in enumerate(p16)]
        return data, cuts, None
    data = b''.join(p16.values())
    cuts = [(f'ECB(P16={k})', slice(16 * i, 16 * i + 16)) for i, k in enumerate(p16)]
    o = len(data)
    data += (0).to_bytes(8, 'big') + (1).to_bytes(8, 'big') + (0).to_bytes(8, 'little') + (1).to_bytes(8, 'little')
    cuts += [('CTR0(u64be)', slice(o, o + 16)), ('CTR0(u64le)', slice(o + 16, o + 32))]
    p8 = C.plaintext_constants(8)
    return data, cuts, p8


def run_keyfc(rec, names, counters, log=print):
    N = len(counters)
    for name in names:
        cipher = CIPHERS[name]
        if cipher.keylen is None:
            continue
        data, cuts, p8 = keyfc_layout(cipher.bs)
        D = np.frombuffer(data, np.uint8)[None].repeat(N, 0)
        t = time.time()
        kencs = key_encodings(cipher.keylen)
        nh = 0
        for kname, kf in kencs.items():
            keys = kf(counters)
            labels, preds = [], []
            for d, dec in (('E', False), ('D', True)):
                out = cipher.ecb_mk(keys, D, dec)
                for lab, sl in cuts:
                    preds.append(out[:, sl])
                    labels.append(f'{name}|{kname}|{d}|{lab}')
                if p8 is not None:
                    P8 = np.frombuffer(b''.join(p8.values()), np.uint8)[None].repeat(N, 0)
                    first = cipher.ecb_mk(keys, P8, dec)
                    second = cipher.ecb_mk(keys, first, dec)
                    for i, k in enumerate(p8):
                        preds.append(np.concatenate([first[:, 8 * i:8 * i + 8], second[:, 8 * i:8 * i + 8]], 1))
                        labels.append(f'{name}|{kname}|{d}|chain(P8={k})')
            rec.add(f'keyfc:{name}', labels, np.stack(preds))
            nh += len(labels)
        log(f'{name}: {len(kencs)} key encodings, {nh} hypotheses, {time.time() - t:.1f}s')


# ----------------------------------------------------------------------------- controls
def planted_truths(counters):
    """Independent straight-line computations of a few constructions (not via block_dict_preds / run_keyfc)."""
    import hashlib
    from cryptography.hazmat.primitives.ciphers import Cipher, modes, algorithms
    import cryptography.hazmat.decrepit.ciphers.algorithms as Dalg
    out = {}
    # 1. AES-192, key = SHA-256("Juche")[:24], CTR at byte offset 44c over u32le@8 in an FF block, encrypt
    k = hashlib.sha256(b'Juche').digest()[:24]
    e = Cipher(algorithms.AES(k), modes.ECB()).encryptor()
    rows = []
    for c in counters:
        o = 44 * int(c)
        stream = b''
        for i in (o // 16, o // 16 + 1):
            b = bytearray(b'\xff' * 16)
            b[8:12] = (i & 0xFFFFFFFF).to_bytes(4, 'little')
            stream += e.update(bytes(b))
        rows.append(stream[o % 16:o % 16 + 16])
    out['AES-192|"Juche"/sha256|u32le@8/FF|E|ctr44c'] = ('dict', 'AES-192', np.frombuffer(b''.join(rows), np.uint8).reshape(-1, 16))
    # 2. GOST 28147-89 CryptoPro-A (classic LE), key = MD5("KCBS-2") tiled to 32, chain of decryptions of ASCII decimal
    g = CIPHERS['GOST-cpA-LE']
    k = hashlib.md5(b'KCBS-2').digest() * 2
    rows = []
    for c in counters:
        b = (b'%08d' % int(c))[-8:]
        x1 = g.ecb(k, b, dec=True)
        rows.append(x1 + g.ecb(k, x1, dec=True))
    out['GOST-cpA-LE|"KCBS-2"/md5|dec/right0|D|chain'] = ('dict', 'GOST-cpA-LE', np.frombuffer(b''.join(rows), np.uint8).reshape(-1, 16))
    # 3. SEED keyed by the counter (u32le at offset 4 of an FF key), decrypting the constant "DPRK" zero-padded
    rows = []
    for c in counters:
        kk = bytearray(b'\xff' * 16)
        kk[4:8] = int(c).to_bytes(4, 'little')
        dctx = Cipher(Dalg.SEED(bytes(kk)), modes.ECB()).decryptor()
        rows.append(dctx.update(b'DPRK' + bytes(12)))
    out['SEED|k:u32le@4/FF|D|P="DPRK"/zpad'] = ('keyfc', 'SEED', np.frombuffer(b''.join(rows), np.uint8).reshape(-1, 16))
    # 4. near miss: TEA (BE), key "DPRK" zero-padded, blocks (2c, 2c+1) as u32be@4, encrypt, then every byte XOR 0x5A
    t = CIPHERS['TEA-BE']
    rows = []
    for c in counters:
        b = (2 * int(c)).to_bytes(8, 'big') + (2 * int(c) + 1).to_bytes(8, 'big')
        rows.append(bytes(x ^ 0x5A for x in t.ecb(b'DPRK' + bytes(12), b)))
    out['NEARMISS TEA-BE|"DPRK"/zpad|u32be@4/00|E|off16c(2c,2c+1) xor 5A'] = ('dict', 'TEA-BE', np.frombuffer(b''.join(rows), np.uint8).reshape(-1, 16))
    return out


def run_controls(counters, log=print):
    res = {}
    for label, (kind, cipher, truth) in planted_truths(counters).items():
        rec = C.Recorder(truth, C.derangement(len(counters)))
        (run_dict if kind == 'dict' else run_keyfc)(rec, [cipher], counters, log=lambda *a: None)
        s = rec.summary(family_size=rec.n)
        top = s['true_strongest'][0]
        found_exact = any(e['exact16'] == len(counters) for e in s['true_exact'])
        res[label] = dict(hypotheses_in_planted_run=rec.n, top=top, exact_full_rows=found_exact,
                          neg_strongest=s['neg_strongest'][0], match_score_top=s['true_strongest_match_score'][:1])
        log(f'planted {label}: top={top["label"]} exact16={top["exact16"]} p_bonf={top["p_bonferroni"]:.3g} '
            f'neg_p_bonf={s["neg_strongest"][0]["p_bonferroni"]:.3g}')
    return res


def main(mode, out=None):
    d = C.load()
    counters, ks = d['counter'], d['ks']
    t0 = time.time()
    if mode == 'controls':
        res = run_controls(counters)
        C.dump(res, out or C.OUT / 'controls_block.json')
        return
    rec = C.Recorder(ks, C.derangement(len(counters)))
    if mode == 'dict16':
        run_dict(rec, DICT16, counters)
    elif mode == 'dict8':
        run_dict(rec, DICT8, counters)
    elif mode == 'keyfc':
        run_keyfc(rec, list(CIPHERS), counters)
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
