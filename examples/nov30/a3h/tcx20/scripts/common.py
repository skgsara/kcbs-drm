"""Shared helpers for the TCX20 kill test (work/a3h/tcx20)."""
import hashlib, json, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
ROOT = OUT.parents[2]
RESULTS = OUT/'results'
STREAMS = ROOT/'work/phase1/streams'
sys.path.insert(0, str(OUT/'probe'))
sys.path.insert(0, str(ROOT/'scripts'))
from tcxprobe import (TcxProbe, TcxPool, REC_DTYPE, canonical, determined, smooth3, cosine, is_tcx20,  # noqa
                      frame_bits, MARKS, VALS, KIND_SPEC, MASK_START)

KEYED = np.arange(0, 32, 3)   # payload byte of mask index j
EVS_DEC = ROOT/'work/evs_gcc_independent/EVS_dec'
MUSIC = {'eval': ['nov27-programme', 'wangjaesan-02-seashore', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin'],
         'prior': ['wjs-01-happy-country', 'wjs-04-merry-laughter', 'wjs-07-wellside', 'wjs-10-return-voyage',
                   'wjs-13-cuckoos']}
SPEECH = {'eval': ['librivox-en-spc160-anticipation', 'librivox-en-spc160-duringmusic', 'librivox-en-spc160-withaflower',
                   'librivox-ko-hyun-01'],
          'prior': ['librivox-ko-hyun-02', 'librivox-ko-hyun-03']}


def sources(kind='all'):
    out = []
    for d in ((MUSIC, SPEECH) if kind == 'all' else (MUSIC,) if kind == 'music' else (SPEECH,)):
        for pool, names in d.items():
            out += [(pool, n) for n in names]
    return out


def load_source(pool, name):
    p = STREAMS/pool/(name + '.npz')
    return np.load(p)['frames'].astype(np.uint8), p


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def jdump(obj, path):
    Path(path).write_text(json.dumps(obj, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))


def set_byte(frames, j, values):
    """frames (..., 33): set masked byte j (payload 3j = frame byte 1+3j) to values (broadcast)."""
    out = np.array(frames, np.uint8, copy=True)
    out[..., 1 + 3*j] = values
    return out


# ---------------------------------------------------------------------------
# broadcast DEV captures (role-0 frames under CRC-supported text-side keys)
# ---------------------------------------------------------------------------
REF = ROOT/'contrib/kcbsdrm/reference'
KEYS = ROOT/'contrib/kcbsdrm/keys'
DEV_CAPTURES = {   # DEV only; the four TEST captures are not read by this study
    'nov25-0448+0457-3205-hik': (['sf_2026-11-25_0448KST_3205_hik.bin', 'sf_2026-11-25_0457KST_3205_hik.bin'],
                                 'keys_2026-11-25.npz'),
    'nov25-1246-6140-merged': (['sf_2026-11-25_1246KST_6140_merged.bin'], 'keys_2026-11-25_1246KST_merged.npz'),
}


def dev_groups():
    """{capture: [(counter, frames (60,33) as received, ks16, crc16)]}, unique counters per capture."""
    sys.path.insert(0, str(ROOT/'contrib/kcbsdrm/scripts'))
    from pair_analyze import records, trim_loop, integrity, groups, counter
    from evs_candidates import group_frames_from_du
    out, inputs = {}, {}
    for cap, (dumps, keyf) in DEV_CAPTURES.items():
        z = np.load(KEYS/keyf)
        ks = {int(c): (k, s) for c, k, s in zip(z['counters'], z['ks'], z['crc_supported'])}
        inputs[keyf] = sha256(KEYS/keyf)
        seen, rows = set(), []
        for d in dumps:
            inputs[d] = sha256(REF/d)
            r = trim_loop(records(REF/d)[0])[0]
            du, good = integrity(r)[:2]
            for i in groups(du, good):
                c = counter(du, i)
                if c in seen or c not in ks:
                    continue
                seen.add(c)
                rows.append((c, group_frames_from_du(du[i:i+3]).copy(), ks[c][0], ks[c][1]))
        out[cap] = rows
    return out, inputs


def role0_frames(rows):
    """Clear role-0 frames of groups whose ks[0..10] are all CRC-supported: (n,33), counters."""
    fr, cn = [], []
    for c, g, ks, crc in rows:
        if not np.all(crc[:11]):
            continue
        f = g[0::4].copy()
        f[:, 1 + KEYED] ^= np.asarray(ks[:11], np.uint8)
        fr.append(f); cn += [c]*len(f)
    return (np.concatenate(fr) if fr else np.zeros((0, 33), np.uint8)), np.array(cn)
