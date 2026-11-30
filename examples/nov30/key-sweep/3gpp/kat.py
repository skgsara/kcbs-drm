"""Known-answer tests for every primitive the 3gpp family uses, against vectors parsed from the published documents.

    python kat.py LIBGPP REFS_DIR OUT.json

Vectors are parsed (not typed) from the documents in REFS_DIR, whose SHA-256 are recorded in the output:
  133401.txt                 ETSI TS 133 401 V19.2.0 (3GPP TS 33.401) Annex C.1: 128-EEA2 test sets 1-6, incl. counter
                             blocks and AES keystream blocks (also the AES-128 KAT)
  eea3eia3testdatav11.txt    ETSI/SAGE 128-EEA3 & 128-EIA3 Document 3: Implementor's Test Data v1.1:
                             ZUC test sets 1-4 (section 3), 128-EEA3 test sets 1-5 (section 4)
  135203.txt                 ETSI TS 135 203 V19.0.0 (3GPP TS 35.203): KASUMI test sets 1-4, f8 test sets 1-5
  transcribed/test_cryptodev_snow3g_test_vectors.h   DPDK (Intel) transcription of UEA2 Doc 3 f8 test sets
  transcribed/test_CM.py     CryptoMobile transcription of UEA2 Doc 3 SNOW 3G test sets 1-4 and f8 test sets 1-5
                             (the SAGE UEA2 Document 3 itself was not retrievable: GSMA returns 404/blocked; the two
                             transcriptions are required to agree with each other)
  rfc3711.txt                SRTP AES-CM keystream (B.2) and key derivation (B.3)
  rfc1321.txt, rfc3174.txt, rfc6234.txt, sm3.txt (draft-sca-cfrg-sm3-02, GB/T 32905-2016 examples): hash KATs
Exit status is nonzero if any primitive fails; sweep.py refuses to run a construction whose primitive failed.
"""
import ast
import ctypes
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

HDR = re.compile(r'ETSI TS|ETSI$|^\s*ETSI\s*$|3GPP TS \d|3GPP Confidentiality|Implementor|page \d+ of|^\s*\d{1,3}\s*$')


def lib_load(path):
    L = ctypes.CDLL(str(path))
    u8p = ctypes.c_char_p
    L.zuc_keystream.argtypes = [u8p, u8p, ctypes.c_void_p, ctypes.c_int]
    L.snow3g_keystream.argtypes = [u8p, u8p, ctypes.c_void_p, ctypes.c_int]
    for f in ('eea1_keystream', 'eea2_keystream', 'eea3_keystream', 'kasumi_f8_keystream'):
        getattr(L, f).argtypes = [u8p, ctypes.c_uint32, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
    L.kasumi_block.argtypes = [u8p, u8p, ctypes.c_void_p]
    L.kasumi_iterate.argtypes = [u8p, ctypes.c_void_p, ctypes.c_int]
    L.aes128_block.argtypes = [u8p, u8p, ctypes.c_void_p]
    L.aes_ctr_keystream.argtypes = [u8p, u8p, ctypes.c_void_p, ctypes.c_int]
    L.srtp_kdf.argtypes = [u8p, u8p, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
    return L


def words(L, fn, key, iv, n):
    buf = (ctypes.c_uint32 * n)()
    getattr(L, fn)(key, iv, buf, n)
    return b''.join(int(w).to_bytes(4, 'big') for w in buf)


def stream(L, fn, key, count, bearer, direction, nbytes):
    buf = ctypes.create_string_buffer(nbytes)
    getattr(L, fn)(key, count, bearer, direction, buf, nbytes)
    return buf.raw


def masked(b, nbits):
    b = bytearray(b[:(nbits + 7) // 8])
    if nbits % 8:
        b[-1] &= (0xFF << (8 - nbits % 8)) & 0xFF
    return bytes(b)


def hx(s):
    return bytes.fromhex(re.sub(r'\(hex\)|\s', '', s))


# ----------------------------------------------------------------------------- document parsing
def body_lines(text):
    return [ln for ln in text.replace('\x0c', '').split('\n') if ln.strip() and '.....' not in ln and not HDR.search(ln)]


def split_sets(lines, start, stop):
    """Chunks of lines after each 'N.M Test Set k' header between section headers start..stop (regexes)."""
    out, cur, inside = [], None, False
    for ln in lines:
        if re.match(start, ln):
            inside = True
            continue
        if inside and re.match(stop, ln):
            break
        if not inside:
            continue
        m = re.match(r'^\s*[A-Z]?\.?\d+(\.\d+)*\s+Test Set (\d+)\s*$', ln)
        if m:
            cur = {'set': int(m.group(2)), 'lines': []}
            out.append(cur)
        elif cur is not None:
            cur['lines'].append(ln)
    return out


LABEL = re.compile(r'^\s*([A-Za-z][A-Za-z0-9 ]*?)\s*[=:]\s*(.*)$')
HEXRUN = re.compile(r'^\s*(\(hex\))?\s*([0-9A-Fa-f]{2,}(\s+[0-9A-Fa-f]{2,})*)\s*$')


def parse_fields(lines):
    f, cur, mode = {'counter_blocks': [], 'keystream_blocks': [], 'kas_rows': []}, None, None
    for ln in lines:
        m = re.match(r'^\s*(\d+)\s+([0-9A-F]{16})\s+([0-9A-F]{16})\s+([0-9A-F]{2,16})\s*$', ln)
        if m:                                               # KASUMI f8 BLKCNT table row
            f['kas_rows'].append((int(m.group(1)), m.group(2), m.group(3), m.group(4)))
            cur = None
            continue
        if '(bin)' in ln:
            mode = 'skip'
            if LABEL.match(ln):
                cur = None
            continue
        lm = LABEL.match(ln)
        if lm and not HEXRUN.match(ln):
            name, val = lm.group(1).strip().lower(), lm.group(2).strip()
            mode = 'data'
            if name.startswith('counter block'):
                f['counter_blocks'].append(hx(val)); cur = None
            elif name.startswith('keystream block'):
                f['keystream_blocks'].append(hx(val)); cur = None
            elif name in ('key', 'count', 'bearer', 'direction', 'iv', 'input', 'output'):
                f[name] = re.sub(r'\(hex\)|\s', '', val); cur = None
            elif name == 'length':
                f['length'] = int(re.match(r'(\d+)', val).group(1)); cur = None
            elif name in ('plaintext', 'ciphertext', 'message'):
                cur = name
                f[cur] = re.sub(r'\(hex\)|\s', '', val)
            else:
                cur = None
            continue
        if re.match(r'^\s*(BLKCNT|Initialisation|LFSR|Key schedule)', ln):
            cur = None
            continue
        hm = HEXRUN.match(ln)
        if hm and cur and mode == 'data':
            f[cur] += re.sub(r'\s', '', hm.group(2))
        elif ln.strip().startswith('(hex)') and cur:
            mode = 'data'
            f[cur] += re.sub(r'\(hex\)|\s', '', ln)
    return f


# ----------------------------------------------------------------------------- KATs
def kat_eea2(L, refs, res):
    t = (refs / '133401.txt').read_text(errors='replace')
    sets = split_sets(body_lines(t), r'^C\.1\s+128-EEA2', r'^C\.2\s')
    for s in sets:
        f = parse_fields(s['lines'])
        key, cnt, br, d, n = hx(f['key']), int(f['count'], 16), int(f['bearer'], 16), int(f['direction'], 16), f['length']
        pt, ct = hx(f['plaintext']), hx(f['ciphertext'])
        ks = stream(L, 'eea2_keystream', key, cnt, br, d, len(pt))
        ok = masked(bytes(a ^ b for a, b in zip(pt, ks)), n) == masked(ct, n)
        # AES-128 block KAT: published counter block -> keystream block
        blocks_ok = all(_aes(L, key, cb) == kb for cb, kb in zip(f['counter_blocks'], f['keystream_blocks']))
        res.append(dict(primitive='128-EEA2', source='3GPP TS 33.401 V19.2.0 Annex C.1 test set %d' % s['set'],
                        key=f['key'], count=f['count'], bearer=f['bearer'], direction=f['direction'], length=n,
                        ciphertext_head=ct[:16].hex(), passed=bool(ok)))
        res.append(dict(primitive='AES-128 (AES-NI)', source='3GPP TS 33.401 V19.2.0 Annex C.1 test set %d counter/keystream blocks' % s['set'],
                        blocks=len(f['counter_blocks']), first_block=(f['counter_blocks'][0].hex(), f['keystream_blocks'][0].hex()),
                        passed=bool(blocks_ok and len(f['counter_blocks']) > 0)))
    return len(sets)


def _aes(L, key, block):
    out = ctypes.create_string_buffer(16)
    L.aes128_block(key, block, out)
    return out.raw


def kat_zuc_eea3(L, refs, res):
    t = (refs / 'eea3eia3testdatav11.txt').read_text(errors='replace')
    lines = body_lines(t)
    zs = split_sets(lines, r'^3\s+ZUC\s*$', r'^4\s+CONFIDENTIALITY')
    for s in zs:
        txt = '\n'.join(s['lines'])
        key = hx(re.search(r'Key:\s*([0-9a-f ]+)\n', txt).group(1))
        iv = hx(re.search(r'IV:\s*([0-9a-f ]+)\n', txt).group(1))
        z1 = re.search(r'z1:\s*([0-9a-f]{8})', txt).group(1)
        z2 = re.search(r'z2:\s*([0-9a-f]{8})', txt).group(1)
        z2000 = re.search(r'[zZ]2000:\s*([0-9a-f]{8})', txt)
        n = 2000 if z2000 else 2
        out = words(L, 'zuc_keystream', key, iv, n)
        ok = out[:4].hex() == z1 and out[4:8].hex() == z2 and (not z2000 or out[-4:].hex() == z2000.group(1))
        res.append(dict(primitive='ZUC', source='ETSI/SAGE EEA3&EIA3 Doc 3 v1.1 section 3 test set %d' % s['set'],
                        key=key.hex(), iv=iv.hex(), z1=z1, z2=z2, z2000=z2000.group(1) if z2000 else None, passed=bool(ok)))
    es = split_sets(lines, r'^4\s+CONFIDENTIALITY', r'^5\s+INTEGRITY')
    for s in es:
        f = parse_fields(s['lines'])
        key, cnt, br, d, n = hx(f['key']), int(f['count'], 16), int(f['bearer'], 16), int(f['direction'], 16), f['length']
        pt, ct = hx(f['plaintext']), hx(f['ciphertext'])
        ks = stream(L, 'eea3_keystream', key, cnt, br, d, len(pt))
        ok = masked(bytes(a ^ b for a, b in zip(pt, ks)), n) == masked(ct, n)
        res.append(dict(primitive='128-EEA3', source='ETSI/SAGE EEA3&EIA3 Doc 3 v1.1 section 4 test set %d' % s['set'],
                        key=f['key'], count=f['count'], bearer=f['bearer'], direction=f['direction'], length=n,
                        ciphertext_head=ct[:16].hex(), passed=bool(ok)))
    return len(zs), len(es)


def kat_kasumi(L, refs, res):
    t = (refs / '135203.txt').read_text(errors='replace')
    lines = body_lines(t)
    ks_ = split_sets(lines, r'^3\s+KASUMI\s*$', r'^4\s+Confidentiality')
    for s in ks_:
        txt = '\n'.join(s['lines'])
        key = hx(re.search(r'Key\s*[:=]\s*([0-9A-F ]+)\n', txt).group(1))
        m = re.search(r'Input\s*=\s*([0-9A-F ]+)\n.*?After 50 repeated encryptions\s*\n\s*Output\s*=\s*([0-9A-F ]+)', txt, re.S)
        if m:
            blk = ctypes.create_string_buffer(hx(m.group(1)), 8)
            L.kasumi_iterate(key, blk, 50)
            got, want, label = blk.raw[:8], hx(m.group(2)), 'iterated x50'
        else:
            inp = hx(re.search(r'input:\s*([0-9A-F ]+)\n', txt).group(1))
            want = hx(re.search(r'output:\s*([0-9A-F ]+)\n', txt).group(1))
            out = ctypes.create_string_buffer(8)
            L.kasumi_block(key, inp, out)
            got, label = out.raw, 'single block'
        res.append(dict(primitive='KASUMI', source='3GPP TS 35.203 V19.0.0 section 3 test set %d (%s)' % (s['set'], label),
                        key=key.hex(), expected=want.hex(), passed=got == want))
    fs = split_sets(lines, r'^4\s+Confidentiality algorithm f8', r'^5\s+Integrity')
    for s in fs:
        f = parse_fields(s['lines'])
        key, cnt, br, d, n = hx(f['key']), int(f['count'], 16), int(f['bearer'], 16), int(f['direction'], 16), f['length']
        pt = hx(f['plaintext'])
        ks_want = b''.join(bytes.fromhex(r[2]) for r in f['kas_rows'])
        ct_want = b''.join(bytes.fromhex(r[3]) for r in f['kas_rows'])
        ks = stream(L, 'kasumi_f8_keystream', key, cnt, br, d, len(ks_want))
        ct = bytes(a ^ b for a, b in zip(pt, ks))
        ok = ks == ks_want and masked(ct, n) == masked(ct_want, n) and len(f['kas_rows']) > 0
        res.append(dict(primitive='KASUMI f8 (UEA1)', source='3GPP TS 35.203 V19.0.0 section 4 test set %d' % s['set'],
                        key=f['key'], count=f['count'], bearer=f['bearer'], direction=f['direction'], length=n,
                        keystream_head=ks_want[:16].hex(), passed=bool(ok)))
    return len(ks_), len(fs)


def kat_snow(L, refs, res):
    tr = refs / 'transcribed'
    # CryptoMobile: parse literals with ast (no code is executed)
    tree = ast.parse((tr / 'test_CM.py').read_text())
    cm_raw, cm_f8 = [], []
    for fn in tree.body:
        if isinstance(fn, ast.FunctionDef) and re.match(r'snow3g_(F8_)?testset_\d+$', fn.name):
            vals = {}
            for st in fn.body:
                if isinstance(st, ast.Assign) and isinstance(st.targets[0], ast.Name):
                    try:
                        vals[st.targets[0].id] = ast.literal_eval(st.value)
                    except ValueError:
                        pass
            (cm_f8 if 'F8' in fn.name else cm_raw).append((fn.name, vals))
    for name, v in cm_raw:
        out = v['output']
        if isinstance(out, tuple):          # set 4: words 1-3 and word 2500
            ks = words(L, 'snow3g_keystream', v['key'], v['iv'], 2500)
            ok = ks[:12] == out[0] and ks[9996:10000] == out[1]
        else:
            ks = words(L, 'snow3g_keystream', v['key'], v['iv'], len(out) // 4)
            ok = ks == out
        res.append(dict(primitive='SNOW 3G', source='UEA2&UIA2 Doc 3 (SAGE) as transcribed in CryptoMobile test/test_CM.py %s' % name,
                        key=v['key'].hex(), iv=v['iv'].hex(), passed=bool(ok)))
    # DPDK header: f8 test cases
    h = (tr / 'test_cryptodev_snow3g_test_vectors.h').read_text()
    dp = {}
    for m in re.finditer(r'struct snow3g_test_data (snow3g_test_case_\d+) = \{(.*?)\n\};', h, re.S):
        body = m.group(2)

        def field(name):
            mm = re.search(r'\.' + name + r' = \{\s*\.data = \{([^}]*)\}', body)
            return bytes(int(x, 16) for x in re.findall(r'0x([0-9A-Fa-f]{2})', mm.group(1))) if mm else None
        vl = re.search(r'\.validDataLenInBits = \{\s*\.len = (\d+)', body)
        k, iv, pt, ct = field('key'), field('cipher_iv'), field('plaintext'), field('ciphertext')
        if k and iv and pt and ct and vl and len(iv) == 16 and iv[:8] == iv[8:] and iv[5:8] == b'\0\0\0':
            dp[m.group(1)] = (k, iv, pt, ct, int(vl.group(1)))
    agree = 0
    for name, v in cm_f8:
        key, cnt, br, d, n = v['key'], v['count'], v['bearer'], v['direct'], v['bitlen']
        ks = stream(L, 'eea1_keystream', key, cnt, br, d, len(v['data']))
        ok = masked(bytes(a ^ b for a, b in zip(v['data'], ks)), n) == masked(v['output'], n)
        twin = [dn for dn, (k, iv, pt, ct, nb) in dp.items() if k == key and int.from_bytes(iv[:4], 'big') == cnt
                and iv[4] == ((br << 3) | (d << 2)) and masked(ct, n) == masked(v['output'], n)]
        agree += bool(twin)
        res.append(dict(primitive='SNOW 3G f8 (UEA2 = 128-EEA1)',
                        source='UEA2&UIA2 Doc 3 f8 %s: CryptoMobile test_CM.py %s; DPDK twin %s' % (name[-1], name, twin or 'none'),
                        key=key.hex(), count='%08x' % cnt, bearer=br, direction=d, length=n, passed=bool(ok)))
    sage_keys = {bytes.fromhex(r['key']) for r in res if r['primitive'] == 'KASUMI f8 (UEA1)'}
    excluded = sorted(dn for dn, v in dp.items() if v[0] not in sage_keys)
    dp = {dn: v for dn, v in dp.items() if v[0] in sage_keys}
    res.append(dict(primitive='note', source='DPDK cases not built on SAGE f8 inputs (synthetic, ignored): %s' % excluded, passed=True))
    for dn, (k, iv, pt, ct, n) in dp.items():
        cnt, br, d = int.from_bytes(iv[:4], 'big'), iv[4] >> 3, (iv[4] >> 2) & 1
        ks = stream(L, 'eea1_keystream', k, cnt, br, d, len(pt))
        ok = masked(bytes(a ^ b for a, b in zip(pt, ks)), n) == masked(ct, n)
        res.append(dict(primitive='SNOW 3G f8 (UEA2 = 128-EEA1)', source='DPDK app/test/test_cryptodev_snow3g_test_vectors.h %s' % dn,
                        key=k.hex(), count='%08x' % cnt, bearer=br, direction=d, length=n, passed=bool(ok)))
    return len(cm_raw), len(cm_f8), len(dp), agree


def kat_srtp(L, refs, res):
    t = (refs / 'rfc3711.txt').read_text()
    sec = t[t.index('B.2.  AES-CM Test Vectors', 3000):]
    key = hx(re.search(r'Session Key:\s*([0-9A-F]{32})', sec).group(1))
    rows = re.findall(r'^\s*(F0F1F2F3F4F5F6F7F8F9FAFBFCFD[0-9A-F]{4})\s+([0-9A-F]{32})\s*$', sec, re.M)
    ok_all = True
    for ctr, want in rows:
        ok_all &= _aes(L, key, hx(ctr)) == hx(want)
    # also via the CTR path from the first counter (blocks 0..2 consecutive)
    ks = ctypes.create_string_buffer(48)
    L.aes_ctr_keystream(key, hx(rows[0][0]), ks, 48)
    ok_ctr = ks.raw == b''.join(hx(w) for _, w in rows[:3])
    res.append(dict(primitive='SRTP AES-CM keystream', source='RFC 3711 Appendix B.2', session_key=key.hex(),
                    rows=len(rows), first=rows[0], passed=bool(ok_all and ok_ctr and len(rows) == 6)))
    mk = hx(re.search(r'master key:\s*([0-9A-F]{32})', sec).group(1))
    ms = hx(re.search(r'master salt:\s*([0-9A-F]{28})', sec).group(1))
    ck = re.search(r'cipher key:\s*([0-9A-F]{32})', sec).group(1)
    cs = re.search(r'x\*2\^16:\s*0EC675AD498AFEE9B6960B3AABE60000 \(AES-CM input\)\s*\n\s*([0-9A-F]{32})', sec).group(1)
    out_k, out_s = ctypes.create_string_buffer(16), ctypes.create_string_buffer(14)
    L.srtp_kdf(mk, ms, 0, out_k, 16)
    L.srtp_kdf(mk, ms, 2, out_s, 14)
    ok = out_k.raw == hx(ck) and out_s.raw == hx(cs)[:14]
    res.append(dict(primitive='SRTP KDF (AES-CM PRF)', source='RFC 3711 Appendix B.3', master_key=mk.hex(), master_salt=ms.hex(),
                    cipher_key=ck, cipher_salt=cs[:28], passed=bool(ok)))


def kat_hash(refs, res):
    def present(doc, digest):
        norm = re.sub(r'[^0-9a-f]', '', (refs / doc).read_text().lower())
        return digest in norm
    cases = [('MD5', 'rfc1321.txt', 'RFC 1321 A.5', hashlib.md5, [b'', b'abc', b'message digest']),
             ('SHA-1', 'rfc3174.txt', 'RFC 3174 section 7.3 test 1', hashlib.sha1, [b'abc']),
             ('SHA-256', 'rfc6234.txt', 'RFC 6234 section 8.4 TEST1', hashlib.sha256, [b'abc']),
             ('SM3', 'sm3.txt', 'draft-sca-cfrg-sm3-02 A.1/A.2 (GB/T 32905-2016 examples)', lambda m: hashlib.new('sm3', m),
              [b'abc', b'abcd' * 16])]
    for name, doc, src, fn, msgs in cases:
        for m in msgs:
            d = fn(m).hexdigest()
            res.append(dict(primitive=name, source=src, message=m.decode(), digest=d, passed=present(doc, d)))


def main(libpath, refs, out):
    refs = Path(refs)
    L = lib_load(libpath)
    res = []
    counts = {}
    counts['eea2_sets'] = kat_eea2(L, refs, res)
    counts['zuc_sets'], counts['eea3_sets'] = kat_zuc_eea3(L, refs, res)
    counts['kasumi_sets'], counts['f8_sets'] = kat_kasumi(L, refs, res)
    counts['snow_raw'], counts['snow_f8_cm'], counts['snow_f8_dpdk'], counts['snow_f8_cm_dpdk_agree'] = kat_snow(L, refs, res)
    kat_srtp(L, refs, res)
    kat_hash(refs, res)
    docs = {p.name: __import__('hashlib').sha256(p.read_bytes()).hexdigest()
            for p in sorted(refs.rglob('*')) if p.is_file()}
    prim = {}
    for r in res:
        prim.setdefault(r['primitive'], []).append(r['passed'])
    summary = {k: dict(vectors=len(v), passed=sum(v), all_passed=all(v)) for k, v in prim.items()}
    # minimum coverage requirements: a primitive with too few parsed vectors does not count as passed
    need = {'128-EEA2': 6, 'AES-128 (AES-NI)': 6, 'ZUC': 4, '128-EEA3': 5, 'KASUMI': 4, 'KASUMI f8 (UEA1)': 5,
            'SNOW 3G': 4, 'SNOW 3G f8 (UEA2 = 128-EEA1)': 5, 'SRTP AES-CM keystream': 1, 'SRTP KDF (AES-CM PRF)': 1}
    for k, n in need.items():
        s = summary.get(k, dict(vectors=0, passed=0, all_passed=False))
        s['all_passed'] = bool(s['all_passed'] and s['vectors'] >= n)
        summary[k] = s
    if counts['snow_f8_cm_dpdk_agree'] < 3:
        summary['SNOW 3G f8 (UEA2 = 128-EEA1)']['all_passed'] = False
    report = dict(summary=summary, counts=counts, vectors=res, documents_sha256=docs)
    Path(out).write_text(json.dumps(report, indent=1))
    for k, s in summary.items():
        print(('PASS ' if s['all_passed'] else 'FAIL ') + k, '%d/%d' % (s['passed'], s['vectors']))
    print(counts)
    sys.exit(0 if all(s['all_passed'] for s in summary.values()) else 1)


if __name__ == '__main__':
    main(*sys.argv[1:4])
