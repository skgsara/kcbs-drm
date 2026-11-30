"""Shared helpers for the synthetic labelled test of the handoff's late-byte stages.

Frames are 264-bit EVS 13.2 kbps SWB frames (N, 33) uint8 from stock EVS_cod
(examples/nov30/common/prepare_streams.py -> work/phase1/streams/{eval,prior}/*.npz).
A synthetic group is 60 consecutive clear frames; frame f has role f % 4 and cycle f // 4.
Masking: payload byte 3j (frame byte 1 + 3j) of every role-r frame is XORed with mask[r, j];
mask[3, 10] = 0 (clear), as in KCBS-2.
"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STREAMS = ROOT/'work/phase1/streams'
PROBE_DIR = ROOT/'work/handoff-check/probe'
TERM_BINARY = HERE/'probe_term/hq_pulse_probe_term'
sys.path.insert(0, str(PROBE_DIR))
from pulse import (PulseProbe, ProbePool, pulse_matrix, band_energies, smooth3, cosine, mdct_cos,  # noqa: E402,F401
                   zscore, plaintext, suffix_fill, PROBE_SUFFIXES, KEYED, KIND_PULSES, ctx_from_stream,
                   RESET_CTX, determined_bins)

MUSIC = {  # sources whose content is music (receipt.json 'content' or the WJS prior pool)
    'eval': ['nov27-programme', 'wangjaesan-02-seashore', 'librosa-vibeace', 'librosa-brahms', 'librosa-fishin'],
    'prior': ['wjs-01-happy-country', 'wjs-04-merry-laughter', 'wjs-07-wellside', 'wjs-10-return-voyage',
              'wjs-13-cuckoos'],
}
FLAG_TERM, FLAG_TERM_B = 64, 128
AR_FIRST, AR_HALF = 0x4000, 0x8000


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_source(pool, name):
    path = STREAMS/pool/(name + '.npz')
    return np.load(path)['frames'].astype(np.uint8), path


def term_probe(**kw):
    """PulseProbe running the termination-capturing variant (same records + pad0/flags 64,128)."""
    return PulseProbe(binary=TERM_BINARY, **kw)


def term_pool(procs=2, **kw):
    return ProbePool(procs=procs, binary=TERM_BINARY, **kw)


def frame_bits(frames):
    """(..., 264) uint8 bits, MSB first."""
    return np.unpackbits(np.asarray(frames, np.uint8), axis=-1)


def canonical_termination(rec, frames):
    """Exact encoder-consistency test of the TCQ arithmetic block (decoder side).

    The TCQ encoder (lib_enc/tcq_core_enc.c) zero-fills its buffer, arithmetic-codes all symbols,
    ends with ar_encoder_done() (bits_to_follow++, emit b = low >= AR_FIRST followed by the
    pending complements) and pushes exactly bit_budget bits.  Mirroring that, a frame produced by
    the encoder must leave the decoder register (after LoadTCQdata, before ar_decoder_done) at
        value == (b << 15) | (!b << 14)      [bits 13..0 = zero padding]
    where register bit 14 is frame bit bit_ar_end-1, bits 13..0 are frame bits
    [bit_ar_end, bit_ar_end+14) and positions >= bit_tcq_block_end read as 0 (truncation), and
    the never-loaded TCQ bits [bit_ar_end+14, bit_tcq_block_end) must be zero.
    Returns dict of bool arrays (shape rec.shape): ok, reg_ok, tail_ok, captured, overflow."""
    rec = np.asarray(rec)
    frames = np.asarray(frames, np.uint8)
    bits = frame_bits(frames)
    v = rec['pad0'].astype(np.int32) & 0xffff
    b = (rec['flags'] & FLAG_TERM_B) != 0
    captured = ((rec['flags'] & FLAG_TERM) != 0) & (rec['kind'] == KIND_PULSES)
    ar_end = rec['bit_ar_end'].astype(np.int32)
    blk_end = rec['bit_tcq_block_end'].astype(np.int32)
    e = np.where(b, AR_HALF, 0) | np.where(~b & (ar_end - 1 < blk_end), AR_FIRST, 0)
    e = np.where(b & (ar_end - 2 >= blk_end), 0, e)          # b itself truncated (>= 2-bit overflow)
    reg_ok = v == e
    pos = np.arange(264)
    lo = (ar_end + 14)[..., None]
    tail_region = (pos >= lo) & (pos < blk_end[..., None])
    tail_ok = ~(tail_region & (bits == 1)).any(-1)
    return dict(ok=captured & reg_ok & tail_ok, reg_ok=reg_ok, tail_ok=tail_ok, captured=captured,
                overflow=ar_end > blk_end)


# ---------------------------------------------------------------------------
# groups and masks
# ---------------------------------------------------------------------------

def random_mask(rng):
    m = rng.integers(0, 256, (4, 11)).astype(np.uint8)
    m[3, 10] = 0
    return m


def apply_mask(group, mask):
    """(60, 33) clear -> masked (XOR is its own inverse, so this also unmasks)."""
    out = np.array(group, np.uint8, copy=True)
    for f in range(len(out)):
        out[f, 1 + KEYED] ^= mask[f % 4]
    return out


def json_dump(obj, path):
    Path(path).write_text(json.dumps(obj, indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
