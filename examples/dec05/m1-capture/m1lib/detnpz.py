"""Deterministic .npz writer (ANALYSIS-SPEC 6.3: every output except runtime.json is byte-identical across runs).

numpy.savez_compressed stamps each member of the zip with the current time, so two runs write different bytes for the
same arrays and the sha256 that report.json and the units sidecar carry would change from run to run. This writer
writes the same zip layout that numpy.load reads, with a fixed member time, fixed attributes and a fixed compression
level, so the file is a function of the arrays alone (same zlib assumed, as ANALYSIS-SPEC 6.3 says for numpy and
scipy). Importing this module has no side effects.
"""
import os
import zipfile
from pathlib import Path

import numpy as np
from numpy.lib import format as _npformat

_FIXED_DATE = (1980, 1, 1, 0, 0, 0)
_LEVEL = 6


def write_npz(path, arrays):
    """Write arrays (a dict or a sequence of (name, ndarray); order is kept) to path as a compressed npz.

    The write goes to path + '.tmp' and is renamed, so a reader never sees half a file. No pickled object arrays."""
    items = list(arrays.items()) if hasattr(arrays, 'items') else list(arrays)
    path = Path(path)
    tmp = path.with_name(path.name + '.tmp')
    with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=_LEVEL, allowZip64=True) as zf:
        for name, arr in items:
            a = np.ascontiguousarray(arr)
            if a.dtype.hasobject:
                raise ValueError('npz member %r holds Python objects' % (name,))
            info = zipfile.ZipInfo(str(name) + '.npy', date_time=_FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o600 << 16
            with zf.open(info, 'w', force_zip64=True) as f:
                _npformat.write_array(f, a, allow_pickle=False)
    os.replace(tmp, path)
    return path
