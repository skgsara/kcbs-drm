"""Uniform wrappers for every primitive the block family calls. Nothing here is trusted until kat.py passes.

Block ciphers expose  ecb(key, data, dec) -> bytes  and  ecb_mk(keys (nk, L) uint8, data (nk, m*bs) uint8, dec)
-> (nk, m*bs) uint8, the latter for key = f(counter) sweeps (one key per corpus row).
Library ciphers come from `cryptography` (OpenSSL); TEA, XTEA, GOST 28147-89/Magma and Kuznyechik from blockc.c.
"""
import ctypes
import hashlib
import hmac
import subprocess
import warnings
from pathlib import Path

import numpy as np

warnings.simplefilter('ignore')
from cryptography.hazmat.primitives.ciphers import Cipher, modes  # noqa: E402
from cryptography.hazmat.primitives.ciphers import algorithms as A  # noqa: E402
import cryptography.hazmat.decrepit.ciphers.algorithms as D  # noqa: E402

from tables import GOST_SBOXES, KUZ_PI  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = ROOT / 'work/key-sweep/block'
SO = OUT / 'blockc.so'


def _lib():
    OUT.mkdir(parents=True, exist_ok=True)
    src = HERE / 'blockc.c'
    if not SO.exists() or SO.stat().st_mtime < src.stat().st_mtime:
        subprocess.check_call(['gcc', '-O3', '-march=native', '-shared', '-fPIC', '-o', str(SO), str(src)])
    lib = ctypes.CDLL(str(SO))
    lib.kuz_init(bytes(KUZ_PI))
    return lib


LIB = _lib()
u8p = ctypes.c_char_p


def _buf(a):
    a = np.ascontiguousarray(a, np.uint8)
    return a, a.ctypes.data_as(ctypes.c_void_p)


class LibCipher:
    def __init__(self, name, alg, bs, keylen):
        self.name, self.alg, self.bs, self.keylen = name, alg, bs, keylen

    def ecb(self, key, data, dec=False):
        c = Cipher(self.alg(bytes(key)), modes.ECB())
        x = c.decryptor() if dec else c.encryptor()
        return x.update(bytes(data)) + x.finalize()

    def ecb_mk(self, keys, data, dec=False):
        keys = np.asarray(keys, np.uint8)
        data = np.asarray(data, np.uint8)
        out = np.empty_like(data)
        alg, ecb = self.alg, modes.ECB()
        for i in range(len(keys)):
            c = Cipher(alg(keys[i].tobytes()), ecb)
            x = c.decryptor() if dec else c.encryptor()
            out[i] = np.frombuffer(x.update(data[i].tobytes()), np.uint8)
        return out


class CCipher:
    """fn(key, [sbox], in, out, n, dec, [be], [rounds]) style C functions."""

    def __init__(self, name, kind, bs, keylen, be=None, sbox=None, rounds=None):
        self.name, self.kind, self.bs, self.keylen, self.be, self.rounds = name, kind, bs, keylen, be, rounds
        self.sbox = None if sbox is None else np.ascontiguousarray(np.array(sbox, np.uint8))

    def _call(self, mk, key, data, n, m, dec):
        k, kp = _buf(key)
        d, dp = _buf(data)
        out = np.empty_like(d)
        op = out.ctypes.data_as(ctypes.c_void_p)
        dec = int(bool(dec))
        if self.kind in ('tea', 'xtea'):
            f = getattr(LIB, self.kind + ('_ecb_mk' if mk else '_ecb'))
            args = (kp, dp, op, ctypes.c_size_t(n)) + ((ctypes.c_size_t(m),) if mk else ()) + (dec, self.be, self.rounds)
        elif self.kind == 'gost':
            f = LIB.gost_ecb_mk if mk else LIB.gost_ecb
            sp = self.sbox.ctypes.data_as(ctypes.c_void_p)
            args = (kp, sp, dp, op, ctypes.c_size_t(n)) + ((ctypes.c_size_t(m),) if mk else ()) + (dec, self.be)
        elif self.kind == 'kuz':
            f = LIB.kuz_ecb_mk if mk else LIB.kuz_ecb
            args = (kp, dp, op, ctypes.c_size_t(n)) + ((ctypes.c_size_t(m),) if mk else ()) + (dec,)
        f(*args)
        return out

    def ecb(self, key, data, dec=False):
        key = np.frombuffer(bytes(key), np.uint8)
        assert len(key) == self.keylen
        data = np.frombuffer(bytes(data), np.uint8)
        return self._call(False, key, data, len(data) // self.bs, 0, dec).tobytes()

    def ecb_mk(self, keys, data, dec=False):
        keys = np.asarray(keys, np.uint8)
        data = np.asarray(data, np.uint8)
        assert keys.shape[1] == self.keylen
        return self._call(True, keys, data, len(keys), data.shape[1] // self.bs, dec)


GOST_SHORT = {
    'Gost28147-89-TestParamSet (1.2.643.2.2.31.0)': 'test',
    'Gost28147-89-CryptoPro-A (1.2.643.2.2.31.1)': 'cpA',
    'Gost28147-89-CryptoPro-B (1.2.643.2.2.31.2)': 'cpB',
    'Gost28147-89-CryptoPro-C (1.2.643.2.2.31.3)': 'cpC',
    'Gost28147-89-CryptoPro-D (1.2.643.2.2.31.4)': 'cpD',
    'GostR3411-94-TestParamSet (1.2.643.2.2.30.0)': 'r3411test',
    'GostR3411-94-CryptoProParamSet (1.2.643.2.2.30.1)': 'r3411cp',
    'tc26-gost-28147-param-Z (1.2.643.7.1.2.5.1.1)': 'Z',
}


def ciphers():
    """All block-cipher configurations of the family: name -> object with .bs and .keylen (None = variable)."""
    c = {}
    c['AES-128'] = LibCipher('AES-128', A.AES, 16, 16)
    c['AES-192'] = LibCipher('AES-192', A.AES, 16, 24)
    c['AES-256'] = LibCipher('AES-256', A.AES, 16, 32)
    c['SM4'] = LibCipher('SM4', A.SM4, 16, 16)
    c['SEED'] = LibCipher('SEED', D.SEED, 16, 16)
    c['Camellia-128'] = LibCipher('Camellia-128', A.Camellia, 16, 16)
    c['Camellia-192'] = LibCipher('Camellia-192', A.Camellia, 16, 24)
    c['Camellia-256'] = LibCipher('Camellia-256', A.Camellia, 16, 32)
    c['Kuznyechik'] = CCipher('Kuznyechik', 'kuz', 16, 32)
    c['DES'] = LibCipher('DES', D.TripleDES, 8, 8)
    c['3DES-2key'] = LibCipher('3DES-2key', D.TripleDES, 8, 16)
    c['3DES-3key'] = LibCipher('3DES-3key', D.TripleDES, 8, 24)
    for L in (8, 16, 32, 56):
        c[f'Blowfish-{L}'] = LibCipher(f'Blowfish-{L}', D.Blowfish, 8, L)
    c['Blowfish-raw'] = LibCipher('Blowfish-raw', D.Blowfish, 8, None)
    for L in (5, 8, 16):
        c[f'CAST5-{L}'] = LibCipher(f'CAST5-{L}', D.CAST5, 8, L)
    c['CAST5-raw'] = LibCipher('CAST5-raw', D.CAST5, 8, None)
    c['IDEA'] = LibCipher('IDEA', D.IDEA, 8, 16)
    for be in (1, 0):
        e = 'BE' if be else 'LE'
        c[f'TEA-{e}'] = CCipher(f'TEA-{e}', 'tea', 8, 16, be=be, rounds=32)
        c[f'XTEA-{e}'] = CCipher(f'XTEA-{e}', 'xtea', 8, 16, be=be, rounds=32)
        for long, short in GOST_SHORT.items():
            c[f'GOST-{short}-{e}'] = CCipher(f'GOST-{short}-{e}', 'gost', 8, 32, be=be, sbox=GOST_SBOXES[long])
    return c


RAW_RANGE = {'Blowfish-raw': (4, 56), 'CAST5-raw': (5, 16)}


def arc4_stream(key, n):
    c = Cipher(D.ARC4(bytes(key)), mode=None).encryptor()
    return c.update(b'\0' * n)


HASHES = {
    'md5': lambda m: hashlib.md5(m).digest(),
    'sha1': lambda m: hashlib.sha1(m).digest(),
    'sha224': lambda m: hashlib.sha224(m).digest(),
    'sha256': lambda m: hashlib.sha256(m).digest(),
    'sha384': lambda m: hashlib.sha384(m).digest(),
    'sha512': lambda m: hashlib.sha512(m).digest(),
    'sha512_224': lambda m: hashlib.new('sha512_224', m).digest(),
    'sha512_256': lambda m: hashlib.new('sha512_256', m).digest(),
    'sha3_224': lambda m: hashlib.sha3_224(m).digest(),
    'sha3_256': lambda m: hashlib.sha3_256(m).digest(),
    'sha3_384': lambda m: hashlib.sha3_384(m).digest(),
    'sha3_512': lambda m: hashlib.sha3_512(m).digest(),
    'sm3': lambda m: hashlib.new('sm3', m).digest(),
    'blake2b512': lambda m: hashlib.blake2b(m).digest(),
    'blake2b384': lambda m: hashlib.blake2b(m, digest_size=48).digest(),
    'blake2b256': lambda m: hashlib.blake2b(m, digest_size=32).digest(),
    'blake2s256': lambda m: hashlib.blake2s(m).digest(),
    'shake128_16': lambda m: hashlib.shake_128(m).digest(16),
    'shake128_32': lambda m: hashlib.shake_128(m).digest(32),
    'shake256_16': lambda m: hashlib.shake_256(m).digest(16),
    'shake256_64': lambda m: hashlib.shake_256(m).digest(64),
}

HMACS = {
    'hmac-md5': lambda k, m: hmac.digest(k, m, 'md5'),
    'hmac-sha1': lambda k, m: hmac.digest(k, m, 'sha1'),
    'hmac-sha256': lambda k, m: hmac.digest(k, m, 'sha256'),
    'hmac-sm3': lambda k, m: hmac.digest(k, m, 'sm3'),
}


def rc4_extract(keys, offs):
    """keys (n, klen) uint8 -> (n, len(offs), 16) keystream slices at the given byte offsets (C, KAT: RFC 6229)."""
    keys = np.ascontiguousarray(keys, np.uint8)
    offs = np.ascontiguousarray(offs, np.int32)
    out = np.empty((len(keys), len(offs), 16), np.uint8)
    LIB.rc4_extract(keys.ctypes.data_as(ctypes.c_void_p), ctypes.c_int(keys.shape[1]), ctypes.c_size_t(len(keys)),
                    offs.ctypes.data_as(ctypes.c_void_p), ctypes.c_int(len(offs)), out.ctypes.data_as(ctypes.c_void_p))
    return out


def score_batch(P, T):
    """C replica of match.score counts for H hypotheses: returns exact16, max_eq, max_const, byte_equal_total (H,) int32."""
    P = np.ascontiguousarray(P, np.uint8)
    T = np.ascontiguousarray(T, np.uint8)
    H, N, _ = P.shape
    outs = [np.empty(H, np.int32) for _ in range(4)]
    LIB.score_batch(P.ctypes.data_as(ctypes.c_void_p), T.ctypes.data_as(ctypes.c_void_p), ctypes.c_size_t(H),
                    ctypes.c_size_t(N), *[o.ctypes.data_as(ctypes.c_void_p) for o in outs])
    return outs
