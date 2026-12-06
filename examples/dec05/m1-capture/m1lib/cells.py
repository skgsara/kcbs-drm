"""Cell identity, cell validation V1-V4 and the cold-pass state of a cell (ANALYSIS-SPEC 1.1, 1.2, 1.3, 6.6).

A cell is decided by the ARTEFACTS on disk, never by the exit code of receive_drm_iq.py. Importing this module has no side
effects."""
import hashlib
import json
import os
import re
import struct
from collections import namedtuple
from pathlib import Path

import numpy as np

from m1lib.constants import DU_BYTES, RECORD_BYTES, SAMPLE_RATE_HZ, WAV_HEADER_BYTES

STEM_RE = re.compile(r'^(jl1edu|edo)-(6140|3205)-[0-9]{8}T[0-9]{6}Z$')
CellId = namedtuple('CellId', 'site khz stamp')


class CellNameError(ValueError):
    """A *.wav stem that is not a cell: a scout or foreign file. The manifest step and the driver refuse (1.1, 1.6, 6.10)."""


def parse_stem(stem):
    """Cell identity = file stem matching ^(jl1edu|edo)-(6140|3205)-[0-9]{8}T[0-9]{6}Z$: site = text before the first '-',
    kHz = second field, stamp = the trailing field. Anything else (a scout cell carries an extra field such as 'r1') raises
    CellNameError."""
    if not isinstance(stem, str) or STEM_RE.fullmatch(stem) is None:        # fullmatch: '$' alone would admit a trailing newline
        raise CellNameError(f'not a cell stem: {stem!r}')
    site, khz, stamp = stem.split('-')
    return CellId(site, int(khz), stamp)


# ------------------------------------------------------------------------------------------------ receipt, V1-V4

def load_receipt(path):
    """The receipt dict, or None for a missing or empty receipt (V3: no_receipt; the scout had two). An unreadable
    (non-JSON) non-empty file is also None: it carries no usable field."""
    p = Path(path)
    try:
        text = p.read_text()
    except OSError:
        return None
    if not text.strip():
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) and data else None


def _wav_header_ok(header):
    if len(header) != WAV_HEADER_BYTES or header[0:4] != b'RIFF' or header[8:16] != b'WAVEfmt ' or header[36:40] != b'data':
        return False
    size, fmt, channels, rate, _byte_rate, block, bits = struct.unpack('<IHHIIHH', header[16:36])
    return size == 16 and fmt == 1 and channels == 2 and rate == SAMPLE_RATE_HZ and block == 4 and bits == 16


def pcm_sha256(wav_path):
    """sha256 of the PCM bytes: everything after the 44-byte header."""
    h = hashlib.sha256()
    with open(wav_path, 'rb') as fh:
        fh.seek(WAV_HEADER_BYTES)
        for block in iter(lambda: fh.read(1 << 22), b''):
            h.update(block)
    return h.hexdigest()


CellCheck = namedtuple('CellCheck', 'v1 v2 v3 excluded state reasons')


def check_wav(wav_path, receipt):
    """Cell validation V1 to V3 (V4, the csv, is in clock.validate_timing_rows; a failed V4 never excludes a cell).

    V1: the header is 44 bytes of PCM stereo 16-bit 48000 Hz and (file_bytes - 44) / 4 == receipt.sample_pairs; a shorter
        wav is `truncated` (its PCM hash cannot be checked, no byte of it is trusted: EXCLUDED), a longer wav is a failure.
    V2: sha256 of the PCM bytes equals receipt.iq_pcm_sha256 (not evaluated for a truncated or V1-failed wav).
    V3: receipt missing or empty: `no_receipt` (span and clock from the stamp, only arrival tier A3); V1 then checks the
        header and a whole number of sample pairs, V2 is not evaluable.
    Returns CellCheck(v1, v2, v3, excluded, state, reasons): v1/v2 in 'pass'|'fail'|'truncated'|'na', v3 'pass'|'no_receipt',
    state 'valid' | 'no_receipt' | 'truncated' | 'v1_failed' | 'v2_failed' ('excluded' is True for the last three: the cell has
    no valid recording, is reported and never repaired, its time is S7 unless another cell covers it)."""
    size = os.path.getsize(wav_path)
    with open(wav_path, 'rb') as fh:
        header = fh.read(WAV_HEADER_BYTES)
    reasons = []
    if not _wav_header_ok(header):
        reasons.append('bad_header')
        return CellCheck('fail', 'na', 'pass' if receipt else 'no_receipt', True, 'v1_failed', reasons)
    payload = size - WAV_HEADER_BYTES
    if not receipt:
        v1 = 'pass' if payload % 4 == 0 else 'fail'
        if v1 == 'fail':
            reasons.append('payload_not_whole_pairs')
            return CellCheck('fail', 'na', 'no_receipt', True, 'v1_failed', reasons)
        return CellCheck('pass', 'na', 'no_receipt', False, 'no_receipt', ['no_receipt'])
    expected = int(receipt['sample_pairs'])
    if payload < 4 * expected:                 # shorter in bytes, a cut inside a sample pair included: truncated (1.2 V1)
        reasons.append('shorter_than_receipt')
        return CellCheck('truncated', 'na', 'pass', True, 'truncated', reasons)
    if payload > 4 * expected:
        reasons.append('longer_than_receipt')
        return CellCheck('fail', 'na', 'pass', True, 'v1_failed', reasons)
    if pcm_sha256(wav_path) != receipt.get('iq_pcm_sha256'):
        reasons.append('pcm_sha256_mismatch')
        return CellCheck('pass', 'fail', 'pass', True, 'v2_failed', reasons)
    return CellCheck('pass', 'pass', 'pass', False, 'valid', reasons)


# ------------------------------------------------------------------------------------------------ cold-pass state

class TransportError(ValueError):
    """The cold-pass transport is absent or does not load."""


Transport = namedtuple('Transport', 'counters phases du provenance')


def load_transport(rx_dir):
    """rx/transport/data_units.npz (counters, phases, du of shape (N, 716) uint8, equal lengths N >= 0) and
    rx/transport/provenance.json (a JSON object); raises TransportError when either is absent or does not load."""
    tdir = Path(rx_dir) / 'transport'
    npz, prov = tdir / 'data_units.npz', tdir / 'provenance.json'
    if not npz.is_file() or not prov.is_file():
        raise TransportError('transport files absent')
    try:
        with np.load(npz) as z:
            counters, phases, du = z['counters'], z['phases'], z['du']
        provenance = json.loads(prov.read_text())
    except Exception as exc:        # a corrupt npz or json: any failure to load is the same state
        raise TransportError(f'transport does not load: {type(exc).__name__}') from exc
    if not isinstance(provenance, dict):
        raise TransportError('provenance.json is not an object')
    n = len(counters)
    if (len(phases) != n or du.ndim != 2 or du.shape != (n, DU_BYTES) or du.dtype != np.uint8
            or counters.ndim != 1 or phases.ndim != 1):
        raise TransportError('transport arrays have wrong shape or dtype')
    return Transport(counters.astype(np.int64), phases.astype(np.uint8), du, provenance)


ColdState = namedtuple('ColdState', 'state flags transport')


def cold_pass_state(rx_dir, *, exit_code=None, killed=False):
    """Cold-pass state of a cell whose wav is valid (V1, V2 pass), decided by the artefacts (1.3, 6.6):
      ok               rf/msc.bin non-empty with size a multiple of 732, and the transport loads. exit_code != 0 adds the flag
                       cold_exit_nonzero (printed, no other effect).
      no_lock          rf/msc.bin absent or of size 0: zero units, timing pass skipped, the cell counts as RECORDED.
      cold_pass_failed msc.bin non-empty but the transport absent or does not load, or msc.bin size not a multiple of 732, or
                       the cold pass was killed at CELL_WALL_LIMIT_S (killed=True): zero units, timing pass skipped, counted
                       as RECORDED and separately from no_lock; never repaired.
    Returns ColdState(state, flags, transport) with the loaded Transport for state ok, else None. An empty transport
    (N = 0) is ok."""
    rx = Path(rx_dir)
    flags = []
    if killed:
        return ColdState('cold_pass_failed', ['killed_at_wall_limit'], None)
    msc = rx / 'rf' / 'msc.bin'
    size = msc.stat().st_size if msc.is_file() else 0
    if size == 0:
        return ColdState('no_lock', flags, None)
    if size % RECORD_BYTES != 0:
        return ColdState('cold_pass_failed', ['msc_size_not_multiple_of_732'], None)
    try:
        transport = load_transport(rx)
    except TransportError as exc:
        return ColdState('cold_pass_failed', [str(exc)], None)
    if exit_code not in (None, 0):
        flags.append('cold_exit_nonzero')
    return ColdState('ok', flags, transport)
