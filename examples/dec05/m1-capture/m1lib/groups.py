"""groups_<kHz>.csv columns of this layer and the mixed_rx column (ANALYSIS-SPEC 3.3 and 6.2).

groups_<kHz>.csv has one row per counter on air; its columns, in order, are contract.GROUPS_COLUMNS. This module writes
and reads that file as a plain table (the status, coverage and arrival columns are filled by the pieces that own
them; a column a row does not give is an empty field).

mixed_rx (the last column) is 1 iff the group is complete_in and is not complete in time at any single site alone, where
"a site alone" means only the copies of that site's cells, t_ref = that site's earliest phase-2 copy, cutoff = that
t_ref + D_MS, every phase present and byte-identical among the copies admitted by that cutoff (3.3). The value is
decided by the merge step (m1lib/merge.py, GroupMerge.mixed_rx); this module only carries it. mixed_rx is a REQUIRED
column: a reader that does not find it refuses the groups file with the reason missing_column_mixed_rx (read_groups_csv
takes the list of required columns and names every missing one missing_column_<name>). mixed_receiver is the count of
rows with mixed_rx = 1 (0.7). A variant such as "the earliest copies of the three phases do not all come from one
receiver" is a different quantity and is not carried here.

Importing this module has no side effects.
"""
import csv
import io
from pathlib import Path

import numpy as np

from . import contract
from .contract import Refusal

MARGIN_COLUMNS = ('margin5', 'margin8')


# ----------------------------------------------------------------------------------------------------------------
# the table
# ----------------------------------------------------------------------------------------------------------------
def _cell_text(column, value):
    if value is None:
        return ''
    if column in MARGIN_COLUMNS:
        v = np.float32(value)
        if np.isfinite(v) and float(v) != float(value):
            raise ValueError('column %s: %r is not a float32 value' % (column, value))
        return contract.margin_text(v)          # an idle group's +inf is an empty field
    if isinstance(value, (bool, np.bool_)):
        return '1' if value else '0'
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        if not np.isfinite(value):
            raise ValueError('column %s: a non-finite number is written as an empty field only for margins' % column)
        return repr(float(value))
    if isinstance(value, str):
        value.encode('ascii')
        if '\n' in value or '\r' in value:
            raise ValueError('a newline in column %s' % column)
        return value
    raise ValueError('column %s: cannot write %r' % (column, value))


def groups_csv_text(rows):
    """The text of groups_<kHz>.csv for rows (dicts keyed by column name; a missing key is an empty field). Rows must
    be in strictly ascending counter order. LF line ends, ASCII, floats as repr (margins as repr of the float32
    widening), integers exact."""
    cols = contract.GROUPS_COLUMNS
    buf = io.StringIO(newline='')
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(cols)
    prev = None
    for row in rows:
        extra = set(row) - set(cols)
        if extra:
            raise ValueError('unknown groups columns %s' % sorted(extra))
        if row.get('counter') is None:
            raise ValueError('every groups row has a counter')
        c = int(row['counter'])
        if prev is not None and c <= prev:
            raise ValueError('groups rows must be sorted by ascending counter')
        prev = c
        w.writerow([_cell_text(col, row.get(col)) for col in cols])
    return buf.getvalue()


def write_groups_csv(path, rows):
    """Write groups_<kHz>.csv; returns its sha256."""
    Path(path).write_text(groups_csv_text(rows), encoding='ascii', newline='')
    return contract.sha256_file(path)


class GroupsTable:
    """groups_<kHz>.csv as read: header (list of names) and rows (list of dicts of text values)."""
    __slots__ = ('header', 'rows')

    def column(self, name, cast=str):
        return [cast(r[name]) for r in self.rows]

    def by_counter(self):
        return {int(r['counter']): r for r in self.rows}

    def mixed_rx_counters(self):
        """The counters with mixed_rx = 1; every row must carry 0 or 1."""
        out = []
        for r in self.rows:
            v = r['mixed_rx']
            if v not in ('0', '1'):
                raise ValueError('mixed_rx of counter %s is %r, expected 0 or 1' % (r['counter'], v))
            if v == '1':
                out.append(int(r['counter']))
        return out

    def mixed_receiver(self):
        """The count of groups with mixed_rx = 1 (0.7)."""
        return len(self.mixed_rx_counters())


def read_groups_csv(path, required=()):
    """Read groups_<kHz>.csv. required: the column names the caller needs; every one that is absent from the header
    is a reason missing_column_<name> (in the order of required) and the file is refused (Refusal, block-level). A
    ragged row is a ValueError."""
    text = Path(path).read_text(encoding='ascii')
    reader = csv.reader(io.StringIO(text, newline=''))
    try:
        header = next(reader)
    except StopIteration:
        raise ValueError('groups file is empty')
    missing = [c for c in required if c not in header]
    if missing:
        raise Refusal(['missing_column_' + c for c in missing], {'file': Path(path).name})
    t = GroupsTable()
    t.header = header
    t.rows = []
    for i, rec in enumerate(reader, start=2):
        if len(rec) != len(header):
            raise ValueError('groups row %d has %d fields, the header has %d' % (i, len(rec), len(header)))
        t.rows.append(dict(zip(header, rec)))
    return t
