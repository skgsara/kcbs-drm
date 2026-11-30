"""Known-answer tests for every primitive the block family implements or calls.

    python kat.py [KAT_SRC_DIR] [OUT.json]

Vectors come from independent published sources downloaded into work/key-sweep/block/kat-src (see SOURCES).
Vectors typed into this file are checked to occur verbatim in the downloaded document (provenance check), and
file-based vector sets (Botan, Crypto++, libgcrypt, Wycheproof, RFC 6229) are parsed directly. A primitive whose
KAT fails is excluded from the sweep and reported 'not tested'.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prims  # noqa: E402

ROOT = prims.ROOT
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'work/key-sweep/block/kat-src'
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / 'work/key-sweep/block/kat.json'
NUMSWEEP = ROOT / 'work/key-sweep/block/numsweep'

SOURCES = {
    'fips197-2001.pdf': 'FIPS PUB 197 (2001) Appendix C, https://csrc.nist.gov/files/pubs/fips/197/final/docs/fips-197.pdf',
    'draft-ribose-cfrg-sm4.txt': 'GB/T 32907-2016 Appendix A examples as reproduced in draft-ribose-cfrg-sm4-10, https://www.ietf.org/archive/id/draft-ribose-cfrg-sm4-10.txt',
    'rfc4269.txt': 'RFC 4269 Appendix B (SEED), https://www.rfc-editor.org/rfc/rfc4269.txt',
    'rfc3713.txt': 'RFC 3713 Appendix A (Camellia), https://www.rfc-editor.org/rfc/rfc3713.txt',
    'rfc2144.txt': 'RFC 2144 Appendix B.1 (CAST-128), https://www.rfc-editor.org/rfc/rfc2144.txt',
    'rfc8891.txt': 'RFC 8891 Appendix A.3-A.4 (Magma), https://www.rfc-editor.org/rfc/rfc8891.txt',
    'rfc7801.txt': 'RFC 7801 section 5.5 (Kuznyechik), https://www.rfc-editor.org/rfc/rfc7801.txt',
    'rfc6229.txt': 'RFC 6229 (RC4 keystream test vectors), https://www.rfc-editor.org/rfc/rfc6229.txt',
    'rfc1321.txt': 'RFC 1321 A.5 (MD5 test suite), https://www.rfc-editor.org/rfc/rfc1321.txt',
    'rfc2202.txt': 'RFC 2202 (HMAC-MD5, HMAC-SHA1), https://www.rfc-editor.org/rfc/rfc2202.txt',
    'rfc4231.txt': 'RFC 4231 (HMAC-SHA-256), https://www.rfc-editor.org/rfc/rfc4231.txt',
    'rfc7693.txt': 'RFC 7693 Appendix A/B (BLAKE2b-512, BLAKE2s-256 of "abc"), https://www.rfc-editor.org/rfc/rfc7693.txt',
    'draft-sca-cfrg-sm3.txt': 'GB/T 32905-2016 Appendix A examples as reproduced in draft-sca-cfrg-sm3-02, https://www.ietf.org/archive/id/draft-sca-cfrg-sm3-02.txt',
    'nist_SHA512_224.pdf': 'NIST CSRC example values SHA512_224.pdf, https://csrc.nist.gov/CSRC/media/Projects/Cryptographic-Standards-and-Guidelines/documents/examples/SHA512_224.pdf',
    'libgcrypt_basic.c': 'libgcrypt tests/basic.c check_gost28147_cipher_basic, https://raw.githubusercontent.com/gpg/libgcrypt/master/tests/basic.c',
    'cryptopp_tea.txt': 'Crypto++ TestVectors/tea.txt (source: klockstone teavect.htm), https://raw.githubusercontent.com/weidai11/cryptopp/master/TestVectors/tea.txt',
    'schneier_bf_vectors.txt': 'Eric Young Blowfish test vectors on schneier.com, https://www.schneier.com/wp-content/uploads/2015/12/vectors-2.txt',
    'wycheproof_hmac_sm3_test.json': 'Wycheproof hmac_sm3_test.json, https://raw.githubusercontent.com/C2SP/wycheproof/main/testvectors_v1/hmac_sm3_test.json',
    'botan': 'Botan src/tests/data/{block,hash}/*.vec, https://raw.githubusercontent.com/randombit/botan/master/src/tests/data/',
}

H = bytes.fromhex
results = {}


def norm(text):
    return re.sub(r'(0x|[\s:,])', '', text).lower()


_doc_cache = {}


def provenance(doc, *hexes):
    if doc not in _doc_cache:
        p = SRC / doc
        if p.suffix == '.pdf':
            txt = subprocess.run(['pdftotext', str(p), '-'], capture_output=True, text=True).stdout
        else:
            txt = p.read_text(errors='replace')
        _doc_cache[doc] = norm(txt)
    t = _doc_cache[doc]
    return all(norm(h) in t for h in hexes)


def record(name, ok, n, source, samples):
    r = results.setdefault(name, dict(passed=True, vectors=0, sources=[], samples=[]))
    r['passed'] = bool(r['passed'] and ok)
    r['vectors'] += n
    if source not in r['sources']:
        r['sources'].append(source)
    r['samples'] = (r['samples'] + samples)[:4]


def block_vectors(cipher, vecs, source, doc=None, prefix_check=True):
    """vecs: list of (key, pt, ct) hex. Encrypt and decrypt must both match."""
    ok, samples = True, []
    for k, p, c in vecs:
        if doc and prefix_check:
            ok &= provenance(doc, k, p, c) if doc != 'multi' else True
        e = cipher.ecb(H(k), H(p))
        d = cipher.ecb(H(k), H(c), dec=True)
        good = e == H(c) and d == H(p)
        ok &= good
        if len(samples) < 3:
            samples.append(dict(key=k, pt=p, ct=c, ok=good))
    return ok, samples


def botan(path, section=None):
    """parse a Botan .vec file -> {section: [dict]}"""
    out, sec, cur = {}, None, {}
    for line in (SRC / path).read_text().splitlines():
        line = line.strip()
        if line.startswith('['):
            sec = line[1:-1]
            out.setdefault(sec, [])
            continue
        if not line or line.startswith('#'):
            if cur:
                out[sec].append(cur)
                cur = {}
            continue
        if '=' in line:
            k, v = [x.strip() for x in line.split('=', 1)]
            cur[k] = v
            if k == 'Out' and sec is not None:
                out[sec].append(cur)
                cur = {}
    if cur and sec:
        out[sec].append(cur)
    return out if section is None else out[section]


C = prims.ciphers()


def kat_block():
    # AES: FIPS-197 Appendix C + Botan aes.vec
    fips = [('000102030405060708090a0b0c0d0e0f', '00112233445566778899aabbccddeeff', '69c4e0d86a7b0430d8cdb78070b4c55a'),
            ('000102030405060708090a0b0c0d0e0f1011121314151617', '00112233445566778899aabbccddeeff', 'dda97ca4864cdfe06eaf70a0ec0d7191'),
            ('000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f', '00112233445566778899aabbccddeeff', '8ea2b7ca516745bfeafc49904b496089')]
    for (k, p, c), name in zip(fips, ('AES-128', 'AES-192', 'AES-256')):
        ok, s = block_vectors(C[name], [(k, p, c)], SOURCES['fips197-2001.pdf'], 'fips197-2001.pdf')
        record(name, ok, 1, SOURCES['fips197-2001.pdf'], s)
    bv = botan('botan_aes.vec')
    for sec, name in (('AES-128', 'AES-128'), ('AES-192', 'AES-192'), ('AES-256', 'AES-256')):
        vecs = [(v['Key'], v['In'], v['Out']) for v in bv[sec]]
        ok, s = block_vectors(C[name], vecs, SOURCES['botan'])
        record(name, ok, len(vecs), SOURCES['botan'] + 'block/aes.vec', [])
    # SM4: GB/T 32907 example 1 and the 10^6-iteration example 2
    k = '0123456789abcdeffedcba9876543210'
    ok, s = block_vectors(C['SM4'], [(k, k, '681edf34d206965e86b3e94f536e4246')], None)
    ok &= provenance('draft-ribose-cfrg-sm4.txt', '0x681edf34, 0xd206965e', '0x595298c7, 0xc6fd271f')
    from cryptography.hazmat.primitives.ciphers import Cipher, modes, algorithms
    e = Cipher(algorithms.SM4(H(k)), modes.ECB()).encryptor()
    x = H(k)
    for _ in range(1000000):
        x = e.update(x)
    ok2 = x == H('595298c7c6fd271f0402f804c33d3f66')
    s.append(dict(key=k, pt=k, ct='595298c7c6fd271f0402f804c33d3f66', note='10^6 iterations', ok=ok2))
    record('SM4', ok and ok2, 2, SOURCES['draft-ribose-cfrg-sm4.txt'], s)
    vecs = [(v['Key'], v['In'], v['Out']) for v in botan('botan_sm4.vec', 'SM4')]
    ok, _ = block_vectors(C['SM4'], vecs, None)
    record('SM4', ok, len(vecs), SOURCES['botan'] + 'block/sm4.vec', [])
    # SEED RFC 4269 B.1-B.4
    seed = [('00000000000000000000000000000000', '000102030405060708090A0B0C0D0E0F', '5EBAC6E0054E166819AFF1CC6D346CDB'),
            ('000102030405060708090A0B0C0D0E0F', '00000000000000000000000000000000', 'C11F22F20140505084483597E4370F43'),
            ('4706480851E61BE85D74BFB3FD956185', '83A2F8A288641FB9A4E9A5CC2F131C7D', 'EE54D13EBCAE706D226BC3142CD40D4A'),
            ('28DBC3BC49FFD87DCFA509B11D422BE7', 'B41E6BE2EBA84A148E2EED84593C5EC7', '9B9B7BFCD1813CB95D0B3618F40F5122')]
    ok, s = block_vectors(C['SEED'], seed, None, 'rfc4269.txt')
    ok &= all(provenance('rfc4269.txt', a, b, c) for a, b, c in seed)
    record('SEED', ok, 4, SOURCES['rfc4269.txt'], s)
    # Camellia RFC 3713 Appendix A
    cam = [('Camellia-128', '0123456789abcdeffedcba9876543210', '67673138549669730857065648eabe43'),
           ('Camellia-192', '0123456789abcdeffedcba98765432100011223344556677', 'b4993401b3e996f84ee5cee7d79b09b9'),
           ('Camellia-256', '0123456789abcdeffedcba987654321000112233445566778899aabbccddeeff', '9acc237dff16d76c20ef7c919e3a7509')]
    for name, k, c in cam:
        ok, s = block_vectors(C[name], [(k, '0123456789abcdeffedcba9876543210', c)], None)
        ok &= provenance('rfc3713.txt', k, c)
        record(name, ok, 1, SOURCES['rfc3713.txt'], s)
    bc = botan('botan_camellia.vec')
    for name in ('Camellia-128', 'Camellia-192', 'Camellia-256'):
        vecs = [(v['Key'], v['In'], v['Out']) for v in bc[name]]
        ok, _ = block_vectors(C[name], vecs, None)
        record(name, ok, len(vecs), SOURCES['botan'] + 'block/camellia.vec', [])
    # Kuznyechik RFC 7801 + Botan
    kz = ('8899aabbccddeeff0011223344556677fedcba98765432100123456789abcdef', '1122334455667700ffeeddccbbaa9988', '7f679d90bebc24305a468d42b9d4edcd')
    ok, s = block_vectors(C['Kuznyechik'], [kz], None)
    ok &= provenance('rfc7801.txt', kz[0], kz[1], kz[2])
    record('Kuznyechik', ok, 1, SOURCES['rfc7801.txt'], s)
    vecs = [(v['Key'], v['In'], v['Out']) for v in botan('botan_kuznyechik.vec', 'Kuznyechik')]
    ok, _ = block_vectors(C['Kuznyechik'], vecs, None)
    record('Kuznyechik', ok, len(vecs), SOURCES['botan'] + 'block/kuznyechik.vec', [])
    # DES / 3DES: Botan des.vec
    bd = botan('botan_des.vec')
    vecs = [(v['Key'], v['In'], v['Out']) for v in bd['DES']]
    ok, s = block_vectors(C['DES'], vecs, None)
    record('DES', ok, len(vecs), SOURCES['botan'] + 'block/des.vec [DES]', s)
    v2 = [(v['Key'], v['In'], v['Out']) for v in bd['TripleDES'] if len(v['Key']) == 32]
    v3 = [(v['Key'], v['In'], v['Out']) for v in bd['TripleDES'] if len(v['Key']) == 48]
    ok, s = block_vectors(C['3DES-2key'], v2, None)
    record('3DES-2key', ok, len(v2), SOURCES['botan'] + 'block/des.vec [TripleDES]', s)
    ok, s = block_vectors(C['3DES-3key'], v3, None)
    record('3DES-3key', ok, len(v3), SOURCES['botan'] + 'block/des.vec [TripleDES]', s)
    # Blowfish: Eric Young vectors (ecb table and set_key table) + Botan
    txt = (SRC / 'schneier_bf_vectors.txt').read_text()
    ecb = re.findall(r'^([0-9A-F]{16})\s+([0-9A-F]{16})\s+([0-9A-F]{16})\s*$', txt, re.M)
    setkey = re.findall(r'^c=([0-9A-F]{16}) k\[\s*\d+\]=([0-9A-F]+)\s*$', txt, re.M)
    vecs = list(ecb) + [(k, 'FEDCBA9876543210', c) for c, k in setkey if len(k) >= 8]
    ok, s = block_vectors(C['Blowfish-raw'], vecs, None)
    ok &= 'FEDCBA9876543210' in txt
    for name in ('Blowfish-8', 'Blowfish-16', 'Blowfish-32', 'Blowfish-56', 'Blowfish-raw'):
        record(name, ok and len(vecs) > 40, len(vecs), SOURCES['schneier_bf_vectors.txt'], s)
    vecs = [(v['Key'], v['In'], v['Out']) for v in botan('botan_blowfish.vec', 'Blowfish') if 8 <= len(v['Key']) <= 112]
    ok, _ = block_vectors(C['Blowfish-raw'], vecs, None)
    for name in ('Blowfish-8', 'Blowfish-16', 'Blowfish-32', 'Blowfish-56', 'Blowfish-raw'):
        record(name, ok, len(vecs), SOURCES['botan'] + 'block/blowfish.vec', [])
    # CAST5 RFC 2144 B.1
    cv = [('0123456712345678234567893456789A', '0123456789ABCDEF', '238B4FE5847E44B2'),
          ('01234567123456782345', '0123456789ABCDEF', 'EB6A711A2C02271B'),
          ('0123456712', '0123456789ABCDEF', '7AC816D16E9B302E')]
    ok, s = block_vectors(C['CAST5-raw'], cv, None)
    ok &= all(provenance('rfc2144.txt', *v) for v in cv)
    for name in ('CAST5-5', 'CAST5-8', 'CAST5-16', 'CAST5-raw'):
        record(name, ok, 3, SOURCES['rfc2144.txt'], s)
    vecs = [(v['Key'], v['In'], v['Out']) for v in botan('botan_cast128.vec', 'CAST-128')]
    ok, _ = block_vectors(C['CAST5-raw'], vecs, None)
    for name in ('CAST5-5', 'CAST5-8', 'CAST5-16', 'CAST5-raw'):
        record(name, ok, len(vecs), SOURCES['botan'] + 'block/cast128.vec', [])
    # IDEA: Botan idea.vec
    vecs = [(v['Key'], v['In'], v['Out']) for v in botan('botan_idea.vec', 'IDEA')]
    ok, s = block_vectors(C['IDEA'], vecs, None)
    record('IDEA', ok, len(vecs), SOURCES['botan'] + 'block/idea.vec', s)
    # TEA / XTEA: Crypto++ tea.txt (klockstone reference vectors), words big-endian
    txt = (SRC / 'cryptopp_tea.txt').read_text()
    for block in txt.split('Name: ')[1:]:
        algo = block.split('/')[0]
        vecs = []
        for m in re.finditer(r'Plaintext: ([0-9a-f ]+)\nKey: ([0-9a-f ]+)\n(?:Rounds: (\d+)\n)?Ciphertext: ([0-9a-f ]+)', block):
            vecs.append((m.group(2).replace(' ', ''), m.group(1).replace(' ', ''), m.group(4).replace(' ', ''),
                         int(m.group(3) or 32)))
        for e in ('BE', 'LE'):
            ok, samples = True, []
            for k, p, c, rounds in vecs:
                be = e == 'BE'
                cc = prims.CCipher('x', algo.lower(), 8, 16, be=1, rounds=rounds)
                good = cc.ecb(H(k), H(p)) == H(c) and cc.ecb(H(k), H(c), dec=True) == H(p)
                ok &= good
                if not be:   # LE convention: same words, bytes of each word reversed
                    rev = lambda h: b''.join(H(h)[i:i + 4][::-1] for i in range(0, len(H(h)), 4))
                    cl = prims.CCipher('x', algo.lower(), 8, 16, be=0, rounds=rounds)
                    good = cl.ecb(rev(k), rev(p)) == rev(c) and cl.ecb(rev(k), rev(c), dec=True) == rev(p)
                    ok &= good
                if len(samples) < 2:
                    samples.append(dict(key=k, pt=p, ct=c, rounds=rounds, ok=good))
            r32 = sum(1 for v in vecs if v[3] == 32)
            record(f'{algo}-{e}', ok and r32 > 0, len(vecs), SOURCES['cryptopp_tea.txt'] +
                   ('' if e == 'BE' else ' (LE byte order = per-word byte reversal of the same vectors)'), samples)
    # GOST 28147-89: libgcrypt (all 8 S-box sets, classic LE layout), Botan, RFC 8891 (Magma, BE layout)
    txt = (SRC / 'libgcrypt_basic.c').read_text()
    seg = txt[txt.index('check_gost28147_cipher_basic'):]
    seg = seg[:seg.index('gcry_cipher_hd_t')]
    entries = re.findall(r'\{\s*((?:"[^"]*"\s*)+),\s*"([\d.]+)",\s*((?:"[^"]*"\s*)+),\s*(\d+),\s*((?:"[^"]*"\s*)+),?\s*\}', seg)
    oid2short = {'1.2.643.7.1.2.5.1.1': 'Z', '1.2.643.2.2.31.0': 'test', '1.2.643.2.2.31.1': 'cpA', '1.2.643.2.2.31.2': 'cpB',
                 '1.2.643.2.2.31.3': 'cpC', '1.2.643.2.2.31.4': 'cpD', '1.2.643.2.2.30.0': 'r3411test', '1.2.643.2.2.30.1': 'r3411cp'}
    cstr = lambda s: bytes(int(x, 16) for x in re.findall(r'\\x([0-9a-fA-F]{2})', s)).hex()
    seen = set()
    for kq, oid, pq, n, cq in entries:
        short = oid2short[oid]
        seen.add(short)
        k, p, c = cstr(kq), cstr(pq), cstr(cq)
        ok, s = block_vectors(C[f'GOST-{short}-LE'], [(k, p, c)], None)
        # BE (RFC 8891) layout is the same permutation with every 4-byte word byte-reversed and halves swapped:
        rw = lambda h: b''.join(H(h)[i:i + 4][::-1] for i in range(0, len(H(h)), 4))
        swap = lambda b: b[4:] + b[:4]
        cb = C[f'GOST-{short}-BE']
        okb = cb.ecb(rw(k), swap(rw(p))) == swap(rw(c)) and cb.ecb(rw(k), swap(rw(c)), dec=True) == swap(rw(p))
        record(f'GOST-{short}-LE', ok, 1, SOURCES['libgcrypt_basic.c'] + f' OID {oid}', s)
        record(f'GOST-{short}-BE', okb, 1, SOURCES['libgcrypt_basic.c'] + f' OID {oid} (BE layout mapping)', [])
    assert seen == set(oid2short.values()), seen
    bg = botan('botan_gost_28147.vec')
    for sec, short in (('GOST-28147-89(R3411_94_TestParam)', 'r3411test'), ('GOST-28147-89(R3411_CryptoPro)', 'r3411cp')):
        vecs = [(v['Key'], v['In'], v['Out']) for v in bg[sec]]
        ok, _ = block_vectors(C[f'GOST-{short}-LE'], vecs, None)
        record(f'GOST-{short}-LE', ok, len(vecs), SOURCES['botan'] + 'block/gost_28147.vec', [])
    mg = ('ffeeddccbbaa99887766554433221100f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff', 'fedcba9876543210', '4ee901e5c2d8ca3d')
    ok, s = block_vectors(C['GOST-Z-BE'], [mg], None)
    ok &= provenance('rfc8891.txt', mg[1], mg[2]) and provenance('rfc8891.txt', 'ffeeddccbbaa99887766554433221100f0f1f2f3f4f5f6f7f8f9fafbfcfdfeff')
    record('GOST-Z-BE', ok, 1, SOURCES['rfc8891.txt'], s)


def kat_numsweep():
    """The C AES-NI / SM4 used by the exhaustive numeric sweep."""
    for name, k, p, c in (('numsweep-AES-128', '000102030405060708090a0b0c0d0e0f', '00112233445566778899aabbccddeeff', '69c4e0d86a7b0430d8cdb78070b4c55a'),
                          ('numsweep-SM4', '0123456789abcdeffedcba9876543210', '0123456789abcdeffedcba9876543210', '681edf34d206965e86b3e94f536e4246')):
        algo = 'aes' if 'AES' in name else 'sm4'
        e, _ = subprocess.run([str(NUMSWEEP), 'kat', algo, k, p], capture_output=True, text=True).stdout.split()
        _, d = subprocess.run([str(NUMSWEEP), 'kat', algo, k, c], capture_output=True, text=True).stdout.split()
        ok = e == c and d == p
        rng = np.random.default_rng(7)
        lib = C['AES-128' if algo == 'aes' else 'SM4']
        for _ in range(50):   # cross-check against the KAT-verified library cipher on random inputs
            kk, pp = rng.bytes(16).hex(), rng.bytes(16).hex()
            ee, dd = subprocess.run([str(NUMSWEEP), 'kat', algo, kk, pp], capture_output=True, text=True).stdout.split()
            ok &= ee == lib.ecb(H(kk), H(pp)).hex() and dd == lib.ecb(H(kk), H(pp), dec=True).hex()
        src = SOURCES['fips197-2001.pdf'] if algo == 'aes' else SOURCES['draft-ribose-cfrg-sm4.txt']
        record(name, ok, 51, src + ' (+50 random cross-checks vs KAT-verified library)', [dict(key=k, pt=p, ct=c, ok=ok)])


def kat_rc4():
    txt = (SRC / 'rfc6229.txt').read_text()
    ok, n, samples = True, 0, []
    for blk in re.split(r'\n\s*Key length: ', txt)[1:]:
        m = re.search(r'key: 0x([0-9a-f]+)', blk)
        if not m:
            continue
        key = H(m.group(1))
        rows = re.findall(r'DEC\s+(\d+) HEX\s+[0-9a-f]+:\s+((?:[0-9a-f]{2}\s+){15}[0-9a-f]{2})', blk)
        stream = prims.arc4_stream(key, 4112)
        for off, hx in rows:
            want = H(hx.replace(' ', '').replace('\n', ''))
            good = stream[int(off):int(off) + 16] == want
            ok &= good
            n += 1
            if len(samples) < 3:
                samples.append(dict(key=key.hex(), offset=int(off), keystream=want.hex(), ok=good))
    record('RC4', ok and n == 252, n, SOURCES['rfc6229.txt'], samples)
    # the C batch RC4 used by the sweep, on the same vectors
    ok, n = True, 0
    for blk in re.split(r'\n\s*Key length: ', txt)[1:]:
        m = re.search(r'key: 0x([0-9a-f]+)', blk)
        if not m:
            continue
        key = np.frombuffer(H(m.group(1)), np.uint8)[None]
        rows = re.findall(r'DEC\s+(\d+) HEX\s+[0-9a-f]+:\s+((?:[0-9a-f]{2}\s+){15}[0-9a-f]{2})', blk)
        got = prims.rc4_extract(key, [int(o) for o, _ in rows])[0]
        for (o, hx), g in zip(rows, got):
            ok &= g.tobytes() == H(hx.replace(' ', '').replace('\n', ''))
            n += 1
    record('RC4-C', ok and n == 252, n, SOURCES['rfc6229.txt'], [])


def kat_hash():
    hv = {  # (name, message, digest, source doc)
        'md5': [(b'', 'd41d8cd98f00b204e9800998ecf8427e'), (b'abc', '900150983cd24fb0d6963f7d28e17f72'),
                (b'message digest', 'f96b697d7cb7938d525a2f31aaf161d0'),
                (b'12345678901234567890123456789012345678901234567890123456789012345678901234567890', '57edf4a22be3c955ac49da2e2107b67a')],
    }
    ok, s = True, []
    for m, d in hv['md5']:
        good = prims.HASHES['md5'](m) == H(d) and provenance('rfc1321.txt', d)
        ok &= good
        s.append(dict(msg=m.decode(), digest=d, ok=good))
    record('md5', ok, len(hv['md5']), SOURCES['rfc1321.txt'], s)
    files = {'md5': ('botan_hash_md5.vec', 'MD5'), 'sha1': ('botan_hash_sha1.vec', 'SHA-1'), 'sha224': ('botan_hash_sha2_32.vec', 'SHA-224'),
             'sha256': ('botan_hash_sha2_32.vec', 'SHA-256'), 'sha384': ('botan_hash_sha2_64.vec', 'SHA-384'),
             'sha512': ('botan_hash_sha2_64.vec', 'SHA-512'), 'sha512_256': ('botan_hash_sha2_64.vec', 'SHA-512-256'),
             'sha3_224': ('botan_hash_sha3.vec', 'SHA-3(224)'), 'sha3_256': ('botan_hash_sha3.vec', 'SHA-3(256)'),
             'sha3_384': ('botan_hash_sha3.vec', 'SHA-3(384)'), 'sha3_512': ('botan_hash_sha3.vec', 'SHA-3(512)'),
             'sm3': ('botan_hash_sm3.vec', 'SM3'), 'blake2b512': ('botan_hash_blake2b.vec', 'BLAKE2b(512)'),
             'blake2b384': ('botan_hash_blake2b.vec', 'BLAKE2b(384)'), 'blake2b256': ('botan_hash_blake2b.vec', 'BLAKE2b(256)'),
             'blake2s256': ('botan_hash_blake2s.vec', 'BLAKE2s(256)'), 'shake128_16': ('botan_hash_shake.vec', 'SHAKE-128(128)'),
             'shake256_64': ('botan_hash_shake.vec', 'SHAKE-256(256)')}
    for name, (f, sec) in files.items():
        vecs = [v for v in botan(f, sec) if 'In' in v and 'Out' in v and 'Key' not in v]
        ok, s = True, []
        fn = prims.HASHES[name]
        for v in vecs:
            out = fn(H(v['In']))
            want = H(v['Out'])
            good = out[:len(want)] == want if name == 'shake256_64' else out == want
            ok &= good
            if len(s) < 2:
                s.append(dict(msg=v['In'][:64], digest=v['Out'], ok=good))
        record(name, ok and len(vecs) > 0, len(vecs), SOURCES['botan'] + 'hash/' + f[10:], s)
    # SHAKE long outputs (prefix property for the 32/64-byte variants)
    bs = botan('botan_hash_shake.vec')
    for sec, name, fn in (('SHAKE-128(1120)', 'shake128_32', lambda m: __import__('hashlib').shake_128(m).digest(140)),
                          ('SHAKE-256(2000)', 'shake256_64', lambda m: __import__('hashlib').shake_256(m).digest(250))):
        vecs = bs[sec]
        ok = all(fn(H(v['In'])) == H(v['Out']) for v in vecs)
        record(name, ok and len(vecs) > 0, len(vecs), SOURCES['botan'] + 'hash/shake.vec ' + sec, [])
    bs128 = botan('botan_hash_shake.vec', 'SHAKE-128(128)')
    ok = all(prims.HASHES['shake128_32'](H(v['In']))[:16] == H(v['Out']) for v in bs128)
    record('shake128_32', ok, len(bs128), SOURCES['botan'] + 'hash/shake.vec SHAKE-128(128) prefix', [])
    bs256 = botan('botan_hash_shake.vec', 'SHAKE-256(256)')
    ok = all(prims.HASHES['shake256_16'](H(v['In'])) == H(v['Out'])[:16] for v in bs256)
    record('shake256_16', ok, len(bs256), SOURCES['botan'] + 'hash/shake.vec SHAKE-256(256) prefix', [])
    # FIPS / RFC "abc" vectors with provenance
    d = '4634270f707b6a54daae7530460842e20e37ed265ceee9a43e8924aa'
    good = prims.HASHES['sha512_224'](b'abc') == H(d) and provenance('nist_SHA512_224.pdf', d)
    record('sha512_224', good, 1, SOURCES['nist_SHA512_224.pdf'], [dict(msg='abc', digest=d, ok=good)])
    for name, d, doc in (('sm3', '66c7f0f462eeedd9d1f2d46bdc10e4e24167c4875cf2f7a2297da02b8f4ba8e0', 'draft-sca-cfrg-sm3.txt'),):
        good = prims.HASHES[name](b'abc') == H(d) and provenance(doc, d)
        d2 = 'debe9ff92275b8a138604889c18e5a4d6fdb70e5387e5765293dcba39c0c5732'
        good2 = prims.HASHES[name](b'abcd' * 16) == H(d2) and provenance(doc, d2)
        record(name, good and good2, 2, SOURCES[doc], [dict(msg='abc', digest=d, ok=good), dict(msg='abcd*16', digest=d2, ok=good2)])
    b2b = 'ba80a53f981c4d0d6a2797b69f12f6e94c212f14685ac4b74b12bb6fdbffa2d17d87c5392aab792dc252d5de4533cc9518d38aa8dbf1925ab92386edd4009923'
    b2s = '508c5e8c327c14e2e1a72ba34eeb452f37458b209ed63a294d999b4c86675982'
    g1 = prims.HASHES['blake2b512'](b'abc') == H(b2b) and provenance('rfc7693.txt', b2b[:32])
    g2 = prims.HASHES['blake2s256'](b'abc') == H(b2s) and provenance('rfc7693.txt', b2s[:32])
    record('blake2b512', g1, 1, SOURCES['rfc7693.txt'], [dict(msg='abc', digest=b2b, ok=g1)])
    record('blake2s256', g2, 1, SOURCES['rfc7693.txt'], [dict(msg='abc', digest=b2s, ok=g2)])


def kat_hmac():
    # RFC 2202 test cases 1-7 for MD5 and SHA-1
    t = (SRC / 'rfc2202.txt').read_text()
    t = '\n'.join(ln for ln in t.splitlines() if not ln.startswith(('RFC 2202', 'Cheng'))).replace('\f', '')
    secs = {'hmac-md5': t[t.index('2. Test Cases for HMAC-MD5'):t.index('3. Test Cases for HMAC-SHA-1')],
            'hmac-sha1': t[t.index('3. Test Cases for HMAC-SHA-1'):t.index('4. Security')]}
    for name, sec in secs.items():
        cases = re.findall(r'test_case =\s+(\d+)\s+key =\s+([^\n]+)\n\s*key_len\s+=?\s*(\d+)\s+data =\s+(".*?"|0x[^\n]+)\n\s*data_len =\s+(\d+)\s+digest =\s+0x([0-9a-f]+)', sec, re.S)
        ok, s = True, []

        def val(x):
            x = x.strip()
            m = re.match(r'0x([0-9a-f]+) repeated (\d+) times', x)
            if m:
                return H(m.group(1)) * int(m.group(2))
            if x.startswith('0x'):
                return H(x[2:])
            return re.sub(r'\s*\n\s*', ' ', x.strip('"')).encode()   # case 7 data spans two lines
        first = {}
        for c in cases:   # the RFC 2202 SHA-1 section prints test cases 6 and 7 twice; keep the first occurrence
            first.setdefault(c[0], c)
        cases = [first[k] for k in sorted(first, key=int)]
        for _, key, klen, data, dlen, dig in cases:
            k, dd = val(key), val(data)
            good = len(k) == int(klen) and len(dd) == int(dlen) and prims.HMACS[name](k, dd) == H(dig)
            ok &= good
            if len(s) < 2:
                s.append(dict(key=k.hex()[:40], data=dd[:28].decode(errors='replace'), mac=dig, ok=good))
        record(name, ok and len(cases) == 7, len(cases), SOURCES['rfc2202.txt'], s)
    # RFC 4231 test cases 1, 2, 3, 4, 6, 7 (full) and 5 (truncated)
    t = (SRC / 'rfc4231.txt').read_text()
    t = '\n'.join(ln for ln in t.splitlines() if not ln.startswith(('Nystrom', 'RFC 4231'))).replace('\f', '')
    t = t[:t.index('\n5.  Security')]
    parts = re.split(r'\n4\.\d\.  Test Case (\d)\n', t)
    cases = list(zip(parts[1::2], parts[2::2]))
    ok, n, s = True, 0, []
    for _, body in cases:
        def grab(label):   # RFC 4231 test case 3 prints 'Key' without '='
            m = re.search(label + r'\s+=?\s+((?:[0-9a-f]+\s*(?:\(".*?"\))?\s*)+)', body)
            return H(re.sub(r'\(".*?"\)|\s', '', m.group(1))) if m else None
        k, d = grab('Key'), grab('Data')
        m = re.search(r'HMAC-SHA-256\s+=\s+((?:[0-9a-f]+\s*)+)', body)
        want = H(re.sub(r'\s', '', m.group(1)))
        mac = prims.HMACS['hmac-sha256'](k, d)[:len(want)]
        good = mac == want
        ok &= good
        n += 1
        if len(s) < 2:
            s.append(dict(key=k.hex()[:40], data=d[:28].hex(), mac=want.hex(), ok=good))
    record('hmac-sha256', ok and n == 7, n, SOURCES['rfc4231.txt'], s)
    # Wycheproof HMAC-SM3
    w = json.loads((SRC / 'wycheproof_hmac_sm3_test.json').read_text())
    ok, n, s = True, 0, []
    for g in w['testGroups']:
        for tc in g['tests']:
            mac = prims.HMACS['hmac-sm3'](H(tc['key']), H(tc['msg']))[:g['tagSize'] // 8]
            eq = mac == H(tc['tag'])
            good = eq if tc['result'] == 'valid' else not eq
            ok &= good
            n += 1
            if len(s) < 2 and tc['result'] == 'valid':
                s.append(dict(key=tc['key'], msg=tc['msg'][:32], tag=tc['tag'], ok=good))
    record('hmac-sm3', ok, n, SOURCES['wycheproof_hmac_sm3_test.json'], s)


def main():
    kat_block()
    kat_numsweep()
    kat_rc4()
    kat_hash()
    kat_hmac()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=1))
    bad = [k for k, v in results.items() if not v['passed']]
    for k, v in results.items():
        print(f"{k:22s} {'PASS' if v['passed'] else 'FAIL'} {v['vectors']:5d}  {v['sources'][0][:90]}")
    print('FAILED:', bad)
    expected = set(prims.ciphers()) | set(prims.HASHES) | set(prims.HMACS) | {'RC4', 'RC4-C', 'numsweep-AES-128', 'numsweep-SM4'}
    print('primitives without KAT:', sorted(expected - set(results)))


if __name__ == '__main__':
    main()
