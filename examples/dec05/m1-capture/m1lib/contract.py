"""Shared pieces of the replay output contract (ANALYSIS-SPEC 6.2, interface contract C-1 to C-13).

What lives here: the constants that report.json repeats, the dtypes of keys_<kHz>.npz and units_<kHz>.npz, the
column order of groups_<kHz>.csv, the refusal exception, the text spelling of margins, sha256 helpers and the
one JSON spelling every sidecar and report uses. Importing this module has no side effects.

Nothing here decides a key. The keying rule is m1lib/keys.py, the units and groups files are m1lib/units.py and
m1lib/groups.py, the consumer-side reader is m1lib/interface.py.
"""
import hashlib
import json

import numpy as np

from . import constants as _c

# The six constants report.json carries under "constants" (ANALYSIS-SPEC 6.2). ACCEPT_MARGIN is written here as the
# value the spec fixes; m1lib/keys.py reads the frozen module at run time and refuses when it differs.
ACCEPT_MARGIN = 5.0
CONSTANTS = {
    'T_REF_MS': _c.T_REF_MS,
    'C_REF': _c.C_REF,
    'W_MS': _c.W_MS,
    'D_MS': _c.D_MS,
    'LAMBDA_MS': _c.LAMBDA_MS,
    'ACCEPT_MARGIN': ACCEPT_MARGIN,
}
# The cutoff the units sidecar carries (ANALYSIS-SPEC 6.2, LISTEN-SESSION-SPEC 2.2 item 3).
CUTOFF = {'base': 't_ref', 'D_MS': _c.D_MS, 'LAMBDA_MS': _c.LAMBDA_MS}
DU_BYTES = _c.DU_BYTES

# keys_<kHz>.npz, in the order and dtypes of ANALYSIS-SPEC 6.2 (rows ONLY for complete_in groups, ascending counter).
KEYS_FIELDS = (
    ('counters', 'uint32'),
    ('ks', 'uint8'),
    ('accepted', 'bool'),
    ('margin5', 'float32'),
    ('margin8', 'float32'),
    ('choice', 'int16'),
    ('alt_choice', 'int16'),
    ('rescue', 'uint8'),
    ('t_complete_ns', 'int64'),
    ('prev_used', 'bool'),
)

# units_<kHz>.npz (ANALYSIS-SPEC 6.2): one row per (counter, phase) with at least one copy in any source.
UNITS_FIELDS = (
    ('counters', 'int64'),
    ('phases', 'uint8'),
    ('du', 'uint8'),
    ('held', 'bool'),
    ('in_time', 'bool'),
)

# groups_<kHz>.csv columns, in order (ANALYSIS-SPEC 6.2: the columns of revision 2 are appended at the end so the
# earlier positions stay; mixed_rx is the last and a REQUIRED column).
GROUPS_COLUMNS = (
    'counter', 'window_ms', 'edge', 'status', 'held', 'admitted', 'copies', 't_ref_ns', 't_complete_ns',
    'first_rx', 'prev_used', 'prov', 'margin5', 'margin8', 'choice', 'accepted', 'late_accepted', 'covered',
    'tiers', 'alt_choice', 'rescue', 'mixed_rx',
)

# The members of report.json frequencies[<kHz>] (ANALYSIS-SPEC 6.2) and of the report itself.
REPORT_KEYS = ('spec_sha256', 'constants', 'pins', 'canary', 'frequencies')
FREQUENCY_ENTRY_KEYS = ('valid', 'reasons', 'partial', 'stage', 'outputs', 'checks', 'totals')
STAGES = ('cold', 'timing', 'labels', 'replay', 'scoring', 'drift', 'done')


class Refusal(Exception):
    """A named refusal. reasons: the reason ids in the order found (for example ['missing_column_rescue',
    'missing_column_mixed_rx']); detail: a JSON-able dict (counters listed, the file, ...); run_level: True for
    the refusals that stop a whole run (manifest_mismatch, constants_mismatch; exit 2 in ROLE1-TRUTH-SPEC 3.1),
    False for the reasons that make one frequency-block NOT MEASURED while the others go on."""

    def __init__(self, reasons, detail=None, run_level=False):
        if isinstance(reasons, str):
            reasons = [reasons]
        self.reasons = list(reasons)
        self.detail = dict(detail or {})
        self.run_level = bool(run_level)
        text = ','.join(self.reasons)
        if self.detail:
            text += ' ' + json.dumps(self.detail, sort_keys=True, default=str)
        super().__init__(text)

    @property
    def reason(self):
        return self.reasons[0]


def sha256_bytes(data):
    return hashlib.sha256(bytes(data)).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def dumps_json(obj):
    """The one JSON spelling of the sidecars and reports: keys sorted, indent 1, ASCII only, LF, final newline."""
    return json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=True) + '\n'


def margin_text(x):
    """The text spelling of a margin (ANALYSIS-SPEC 6.2): repr(float(x)) of the exact float64 widening of the float32
    value, 17 significant digits as needed (52.61753463745117, never numpy's shorter 52.617535). A margin that is not
    finite (the +inf of an idle group) is written as an empty field (5.1)."""
    v = np.float32(x)
    if not np.isfinite(v):
        return ''
    return repr(float(v))


def parse_margin_text(text):
    """Inverse of margin_text. An empty field returns None (the +inf of an idle group is not inferred here: the caller
    reads prov). A non-empty text must be the exact float64 widening of a float32 value, else ValueError; the value is
    returned as np.float32."""
    if text == '':
        return None
    d = float(text)
    f = np.float32(d)
    if float(f) != d:
        raise ValueError('margin text %r is not the exact widening of a float32 value' % (text,))
    return f
