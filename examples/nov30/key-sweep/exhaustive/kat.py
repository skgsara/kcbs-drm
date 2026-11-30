"""Known-answer tests for every primitive the exhaustive family uses, against independent published vectors that are
parsed from the downloaded source documents (nothing is typed in by hand):

  AES-128 (exh.c AES-NI batch path, and the `cryptography` library used for planting/confirmation)
    - FIPS 197 (NIST, 2001) Appendix A.1 key expansion w[0..43] and Appendix C.1 cipher / inverse cipher
      https://csrc.nist.gov/files/pubs/fips/197/final/docs/fips-197.pdf
    - NIST CAVP AESAVS known-answer files ECBGFSbox128, ECBKeySbox128, ECBVarKey128, ECBVarTxt128 (encrypt and decrypt)
      https://csrc.nist.gov/CSRC/media/Projects/Cryptographic-Algorithm-Validation-Program/documents/aes/KAT_AES.zip
  SM4 (exh.c table-based batch path, and the `cryptography` library)
    - GB/T 32907-2016 examples 1 and 2 (round keys, ciphertext, 1,000,000-fold encryption) as reproduced in
      draft-ribose-cfrg-sm4-10 Appendix A.1, plus its examples 4-6 and the A.2.1 ECB examples
      https://www.ietf.org/archive/id/draft-ribose-cfrg-sm4-10.txt
    - Botan's sm4.vec ECB vectors (GmSSL- and Botan-generated)
      https://raw.githubusercontent.com/randombit/botan/master/src/tests/data/block/sm4.vec

    python3 kat.py            -> work/key-sweep/exhaustive/kat.json (exit status 1 if anything fails)
"""
import re
import subprocess
import sys
import tempfile

import numpy as np

import lib

SRC = {
    'fips-197.pdf': 'https://csrc.nist.gov/files/pubs/fips/197/final/docs/fips-197.pdf',
    'KAT_AES.zip': 'https://csrc.nist.gov/CSRC/media/Projects/Cryptographic-Algorithm-Validation-Program/documents/aes/KAT_AES.zip',
    'draft-ribose-cfrg-sm4-10.txt': 'https://www.ietf.org/archive/id/draft-ribose-cfrg-sm4-10.txt',
    'botan_sm4.vec': 'https://raw.githubusercontent.com/randombit/botan/master/src/tests/data/block/sm4.vec',
}


# ----------------------------------------------------------------------------- parsers
def fips197():
    t = (lib.KATSRC / 'fips-197.txt').read_text(errors='replace')
    a1 = t[t.index('A.1       Expansion of a 128-bit Cipher Key'):t.index('A.2       Expansion of a 192-bit')]
    key = bytes.fromhex(re.search(r'Cipher Key = ((?:[0-9a-f]{2} ){15}[0-9a-f]{2})', a1).group(1).replace(' ', ''))
    w = {int(i): v for i, v in re.findall(r'\bw(\d) = ([0-9a-f]{8})', a1)}
    for m in re.finditer(r'^\s+(\d+)\s+[0-9a-f]{8}\b.*\s([0-9a-f]{8})\s*$', a1, re.M):
        w[int(m.group(1))] = m.group(2)
    assert sorted(w) == list(range(44)), sorted(w)
    c1 = t[t.index('C.1    AES-128 (Nk=4, Nr=10)'):t.index('C.2   AES-192')]
    pt = re.search(r'PLAINTEXT:\s+([0-9a-f]{32})', c1).group(1)
    k = re.search(r'KEY:\s+([0-9a-f]{32})', c1).group(1)
    ct = re.search(r'round\[10\]\.output\s+([0-9a-f]{32})', c1).group(1)
    inv = re.search(r'round\[10\]\.ioutput\s+([0-9a-f]{32})', c1).group(1)
    vec = [dict(source='FIPS 197 App. C.1 cipher', op='E', key=k, inp=pt, out=ct),
           dict(source='FIPS 197 App. C.1 inverse cipher', op='D', key=k, inp=ct, out=inv)]
    return key.hex(), [w[i] for i in range(44)], vec


def aesavs():
    vec = []
    for name in ('ECBGFSbox128', 'ECBKeySbox128', 'ECBVarKey128', 'ECBVarTxt128'):
        t = (lib.KATSRC / 'KAT_AES' / f'{name}.rsp').read_text()
        enc, dec = t.split('[DECRYPT]')
        for part, op in ((enc, 'E'), (dec, 'D')):
            for m in re.finditer(r'COUNT = (\d+)\s+KEY = ([0-9a-f]{32})\s+(PLAINTEXT|CIPHERTEXT) = ([0-9a-f]{32})\s+'
                                 r'(PLAINTEXT|CIPHERTEXT) = ([0-9a-f]{32})', part):
                vec.append(dict(source=f'NIST AESAVS {name}.rsp {"ENCRYPT" if op == "E" else "DECRYPT"} COUNT={m.group(1)}',
                                op=op, key=m.group(2), inp=m.group(4), out=m.group(6)))
    return vec


def _hexblock(sec, label):
    lines = sec.splitlines()
    for i, ln in enumerate(lines):
        if ln.strip().lower().startswith(label.lower()):
            out = []
            for l2 in lines[i + 1:]:
                if re.match(r'^\s+(?:[0-9A-F]{2} )+[0-9A-F]{2}\s*$', l2):
                    out.append(l2.strip().replace(' ', ''))
                elif l2.strip() == '' or l2.startswith('Tse, et al') or l2.startswith('Internet-Draft') or '\f' in l2:
                    continue
                else:
                    break
            return ''.join(out).lower()
    raise KeyError(label)


def sm4_draft():
    t = (lib.KATSRC / 'draft-ribose-cfrg-sm4-10.txt').read_text(errors='replace')
    body = t[t.index('Appendix A.  Appendix A: Example Calculations', t.index('Appendix A.  Appendix A') + 10):]
    heads = ['A.1.1.  Example 1', 'A.1.2.  Example 2', 'A.1.3.  Example 3', 'A.1.4.  Example 4', 'A.1.5.  Example 5',
             'A.1.6.  Example 6', 'A.2.1.1.  Example 1', 'A.2.1.2.  Example 2', 'A.2.2.  SM4-CBC']
    pos = [body.index('\n' + h) for h in heads]
    sec = {h: body[pos[i]:pos[i + 1]] for i, h in enumerate(heads[:-1])}
    vec, iters = [], []
    s = sec['A.1.1.  Example 1']
    k, p, c = _hexblock(s, 'Encryption key:'), _hexblock(s, 'Plaintext:'), _hexblock(s, 'Ciphertext:')
    key_ex1 = k
    rks = [v.lower() for _, v in sorted(((int(i), v) for i, v in re.findall(r'rk_(\d+)\s*=\s*([0-9A-F]{8})', s)))]
    assert len(rks) == 32
    vec.append(dict(source='GB/T 32907-2016 Example 1 encryption (draft-ribose-cfrg-sm4-10 A.1.1)', op='E', key=k, inp=p, out=c))
    s = sec['A.1.2.  Example 2']
    vec.append(dict(source='GB/T 32907-2016 Example 1 decryption (draft A.1.2)', op='D', key=_hexblock(s, 'Encryption key:'),
                    inp=_hexblock(s, 'Ciphertext:'), out=_hexblock(s, 'Plaintext:')))
    s = sec['A.1.3.  Example 3']
    iters.append(dict(source='GB/T 32907-2016 Example 2, 1,000,000-fold encryption (draft A.1.3)', key=_hexblock(s, 'Encryption Key:'),
                      inp=_hexblock(s, 'Plaintext:'), out=_hexblock(s, 'Ciphertext:'), n=1000000))
    s = sec['A.1.4.  Example 4']
    vec.append(dict(source='draft-ribose-cfrg-sm4-10 A.1.4', op='E', key=_hexblock(s, 'Encryption key:'),
                    inp=_hexblock(s, 'Plaintext:'), out=_hexblock(s, 'Ciphertext:')))
    s = sec['A.1.5.  Example 5']
    vec.append(dict(source='draft-ribose-cfrg-sm4-10 A.1.5', op='D', key=_hexblock(s, 'Encryption key:'),
                    inp=_hexblock(s, 'Ciphertext:'), out=_hexblock(s, 'Plaintext:')))
    s = sec['A.1.6.  Example 6']
    iters.append(dict(source='draft-ribose-cfrg-sm4-10 A.1.6, 1,000,000-fold encryption', key=_hexblock(s, 'Encryption Key:'),
                      inp=_hexblock(s, 'Plaintext:'), out=_hexblock(s, 'Ciphertext:'), n=1000000))
    for h in ('A.2.1.1.  Example 1', 'A.2.1.2.  Example 2'):
        s = sec[h]
        k, p, c = _hexblock(s, 'Encryption Key:'), _hexblock(s, 'Plaintext:'), _hexblock(s, 'Ciphertext:')
        assert len(p) == len(c) == 64
        for j in range(0, 64, 32):
            vec.append(dict(source=f'draft-ribose-cfrg-sm4-10 {h.split()[0]} SM4-ECB block {j // 32}', op='E', key=k,
                            inp=p[j:j + 32], out=c[j:j + 32]))
    return key_ex1, rks, vec, iters, sec['A.1.1.  Example 1']


def botan_sm4():
    vec = []
    t = (lib.KATSRC / 'botan_sm4.vec').read_text()
    for m in re.finditer(r'Key\s*=\s*([0-9A-Fa-f]{32})\s+In\s*=\s*([0-9A-Fa-f]+)\s+Out\s*=\s*([0-9A-Fa-f]+)', t):
        k, p, c = (g.lower() for g in m.groups())
        assert len(p) == len(c) and len(p) % 32 == 0
        for j in range(0, len(p), 32):
            vec.append(dict(source=f'Botan sm4.vec key {k[:8]}.. block {j // 32}', op='E', key=k, inp=p[j:j + 32], out=c[j:j + 32]))
            vec.append(dict(source=f'Botan sm4.vec key {k[:8]}.. block {j // 32} (inverse)', op='D', key=k, inp=c[j:j + 32], out=p[j:j + 32]))
    return vec


# ----------------------------------------------------------------------------- runners
def run_exh(cipher, vecs):
    with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False) as f:
        for v in vecs:
            f.write(f"{v['key']} {v['inp']}\n")
        name = f.name
    out = subprocess.run([str(lib.EXH), 'katfile', cipher, name], capture_output=True, text=True, check=True).stdout.split('\n')
    res = []
    for v, line in zip(vecs, out):
        e, d, ok = line.split()
        got = e if v['op'] == 'E' else d
        res.append(dict(v, got=got, lanes_agree=ok == '1', passed=got == v['out'] and ok == '1'))
    assert len(res) == len(vecs)
    return res


def run_lib(cipher, vecs):
    res = []
    for v in vecs:
        got = lib.ecb(cipher, bytes.fromhex(v['key']), bytes.fromhex(v['inp']), dec=v['op'] == 'D').hex()
        res.append(dict(v, got=got, passed=got == v['out']))
    return res


def iter_lib(cipher, v):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    enc = Cipher(algorithms.SM4(bytes.fromhex(v['key'])), modes.ECB()).encryptor()
    b = bytes.fromhex(v['inp'])
    for _ in range(v['n']):
        b = enc.update(b)
    return b.hex()


def main():
    subprocess.run(['pdftotext', '-layout', str(lib.KATSRC / 'fips-197.pdf'), str(lib.KATSRC / 'fips-197.txt')], check=True)
    report = dict(sources={k: dict(url=u, sha256=lib.sha256(lib.KATSRC / k)) for k, u in SRC.items()},
                  exh_sha256=lib.sha256(lib.EXH), exh_source_sha256=lib.sha256(lib.HERE / 'exh.c'), primitives={})
    akey, w, c1 = fips197()
    aes_vec = c1 + aesavs()
    skey, rks, sm4_vec, sm4_iter, _ = sm4_draft()
    sm4_vec += botan_sm4()

    # AES-128 key schedule (FIPS 197 A.1)
    rk = subprocess.run([str(lib.EXH), 'rk', 'aes', akey], capture_output=True, text=True, check=True).stdout.split()
    got_w = [r[i:i + 8] for r in rk for i in range(0, 32, 8)]
    ks_aes = dict(source='FIPS 197 App. A.1 key expansion', key=akey, expected=w, got=got_w, passed=got_w == w)
    # SM4 key schedule (GB/T 32907-2016 example 1)
    got_rk = subprocess.run([str(lib.EXH), 'rk', 'sm4', skey], capture_output=True, text=True, check=True).stdout.split()
    ks_sm4 = dict(source='GB/T 32907-2016 Example 1 round keys rk_0..rk_31 (draft A.1.1)', key=skey, expected=rks,
                  got=got_rk, passed=got_rk == rks)
    iters_exh, iters_lib = [], []
    for v in sm4_iter:
        out = subprocess.run([str(lib.EXH), 'iter', 'sm4', v['key'], v['inp'], str(v['n'])], capture_output=True, text=True,
                             check=True).stdout
        got = re.search(r'=([0-9a-f]{32}) lanes_agree=(\d)', out)
        iters_exh.append(dict(v, got=got.group(1), passed=got.group(1) == v['out'] and got.group(2) == '1'))
        g2 = iter_lib('sm4', v)
        iters_lib.append(dict(v, got=g2, passed=g2 == v['out']))

    P = report['primitives']
    for name, cipher, impl, vecs, extra in (
            ('AES-128 exh.c (AES-NI)', 'aes', 'exh', aes_vec, [ks_aes]),
            ('AES-128 cryptography/OpenSSL', 'aes', 'lib', aes_vec, []),
            ('SM4 exh.c (table-based)', 'sm4', 'exh', sm4_vec, [ks_sm4] + iters_exh),
            ('SM4 cryptography/OpenSSL', 'sm4', 'lib', sm4_vec, iters_lib)):
        res = run_exh(cipher, vecs) if impl == 'exh' else run_lib(cipher, vecs)
        allv = res + extra
        P[name] = dict(n_vectors=len(allv), n_passed=sum(r['passed'] for r in allv), passed=all(r['passed'] for r in allv),
                       vectors=allv)
        print(f"{name}: {P[name]['n_passed']}/{P[name]['n_vectors']} passed")

    # internal consistency (not a primitive KAT): Python key builder == exh key builder
    rng = np.random.default_rng(lib.SEED)
    kb = []
    for ks in lib.KEYSETS:
        for i in [0, 1, 0x01020304, 0xFFFFFFFF] + [int(x) for x in rng.integers(0, 2**32, 4)]:
            g = subprocess.run([str(lib.EXH), 'key', ks, str(i)], capture_output=True, text=True, check=True).stdout.strip()
            kb.append(dict(keyset=ks, i=i, exh=g, py=lib.key_bytes(ks, i).hex(), passed=g == lib.key_bytes(ks, i).hex()))
    report['key_builder_consistency'] = dict(n=len(kb), passed=all(r['passed'] for r in kb), cases=kb)
    print(f"key builder consistency: {sum(r['passed'] for r in kb)}/{len(kb)}")
    report['all_passed'] = all(p['passed'] for p in P.values()) and report['key_builder_consistency']['passed']
    lib.dump(report, lib.OUT / 'kat.json')
    print('all passed' if report['all_passed'] else 'KAT FAILURE')
    return 0 if report['all_passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
