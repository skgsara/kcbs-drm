"""In-memory store of CRC-checked KCBS data units from one or more receivers (stdlib + numpy only).

Import-safe: importing this module does nothing. It holds the merge rule that scripts/merge_transports.py
applies offline and that the live receiver design (examples/dec05/live-map/README.md, S4) needs online:
a (counter, phase) -> data unit store with first-wins, a byte comparison between sources, a conflict
log and group-complete events.

Vocabulary. A SOURCE is one receiver's stream of data units (any hashable id: a transport path, an
integer, a receiver name). A KEY is (counter, phase), phase in 0, 1, 2. A data unit is 716 bytes that
passed its own CRC. A group is the three units (c, 0), (c, 1), (c, 2).

The rule (identical to the old merge_transports.py):
  * Within one source the FIRST copy of a key wins. Later copies of that key from the same source are
    ignored, whatever their bytes. This is never a conflict.
  * Across sources, the first copy each source holds of a key must be byte-identical. If two sources'
    first copies differ, the key is CONFLICTED: every copy is dropped from the merged set, and the key
    stays dropped for good, even if a later source agrees with one of the copies. (Every unit passed its
    own CRC, so a difference means a CRC false pass or a counter misassignment in one receiver; neither
    side can be trusted.)
  * Consequently the final merged set is the same for every arrival order of the sources' units and for
    every ordering of the sources: a key is merged iff at least one source holds it and all sources'
    first copies agree. Only the order of units INSIDE one source matters (first copy wins).

add() statuses:
  'new'       first copy of this key from any source; the unit enters the merged set. The only status
              that grows the merged set and so the only one that can complete a group.
  'duplicate' the merged set does not change. Either this source already holds a copy of the key (this
              one is ignored, same bytes or not), or this is the source's first copy and it equals the
              merged copy (a cross-source confirmation).
  'conflict'  this is the source's first copy of the key and either it differs from the merged copy (the
              key is dropped now) or the key was already dropped (a later copy that agrees with one side
              is still a conflict). The unit is in the source's own counts but never in the merged set.

Group-complete events. When the merged set gains the last of the three phases of a group, the store
appends (counter, source) to events and calls on_group_complete(counter, source), once per group. Events
are ADVISORY: is_complete(counter) and an event mean "complete NOW", not "complete for good". A source
that arrives later can hold a different copy of one of the group's units; that unit is then dropped, the
group is no longer complete, and the event is never retracted; the dropped unit never comes back. The
authoritative state is complete_groups() / complete_group_count() / is_complete() (and
arrays()), which count only units that are in the merged set now. A live consumer should treat an event as
"worth trying now", and re-read the store, or call is_complete(counter), before committing anything.

Order dependence. The merged set, conflicts(), complete_groups() and arrays() do not depend on the order in
which units arrive (see the rule above). stats, conflict_log and the add() statuses DO: they are
diagnostics of one particular arrival order. Conflict attribution means "this copy arrived after a different
copy", not "this copy is wrong": sources a=x, b=y, c=x in that order give new, conflict (b), conflict (c);
in the order a, c, b they give new, duplicate (a cross-source confirmation), conflict (b). stats['new'] is
the number of add() calls that put a key into the merged set, NOT the merged-unit count: a key that is
dropped later stays counted there. The merged-unit count is unit_count().

Thread safety. Every public method takes one internal re-entrant lock (threading.RLock; add_transport() reads
its file before it takes it), so one writer thread and any number of reader threads may share a store: a
reader sees the state between two add() calls (never half of one), and arrays(), complete_groups(),
report() and events return consistent snapshots (copies; the caller may modify them). add_many() and
add_transport() lock per unit, not per batch, so a reader may see a batch half applied. Several writer
threads are also safe, but feed any one source from one thread (first copy wins is about order inside a
source). arrays() sorts under the lock and copies outside it; write_transport() holds the lock a little
longer so that its arrays and its report are one snapshot, and writes its files outside the lock. stats and
conflict_log are plain attributes that add() updates under the lock: reading them directly never fails
(single dict and list operations) but is not a snapshot consistent with the other accessors.

Callbacks. on_group_complete runs on the thread that called add(), with the lock held, after the store is
fully updated: the unit is merged, the counts and events include it, and is_complete(counter) is True, so
the callback may call any accessor. Keep it short and do not wait in it for another thread that uses the
store. If it raises, the exception propagates out of add() (and out of add_many(), which stops at that row
and loses its tally), but the store is consistent: the unit is stored and the event recorded, so the caller
simply does not get the status of that one call; repeating the add() returns 'duplicate' and does not call
the callback again. Read stats or has_unit() if the status of the raising call matters.

Retention. The store keeps every merged unit for as long as it lives: about 1.1 kB per merged unit (716
data bytes plus the key tuple and the dict and set entries; measured with tracemalloc on 60 000 distinct
units: 1.0 kB with one source, 1.1 kB with two sources holding the same keys), so about 10 MB per hour of
one broadcast (3 units per 1.2 s). Events are small next to that (a tuple per completed group, under 0.1 kB)
but they also accumulate: with the default keep_events=True events returns every event since the start and
drain_events() only moves a bookmark. With keep_events=False drain_events() hands the events over and
releases them, so events then holds only the not yet drained ones; use it for a long-lived live store whose
consumer drains regularly.
"""
import hashlib
import json
from operator import itemgetter
from pathlib import Path
import threading

import numpy as np

DU_BYTES = 716
PHASES = (0, 1, 2)
NEW, DUPLICATE, CONFLICT = 'new', 'duplicate', 'conflict'
_FULL = 0b111


def read_transport_units(transport):
    """Counters (int64), phases (int64), du and the SHA-256 hex of data_units.npz, from a transport dir.

    transport is a receive_drm_iq.py transport directory (data_units.npz with counters, phases, du).
    Row order is the file's, so within-source first-wins follows file order."""
    path = Path(transport)/'data_units.npz'
    with np.load(path) as z:
        counters, phases, du = z['counters'].astype(np.int64), z['phases'].astype(np.int64), z['du']
    return counters, phases, du, hashlib.sha256(path.read_bytes()).hexdigest()


def _as_bytes(du):
    if isinstance(du, (bytes, bytearray, memoryview)):
        data = bytes(du)
    else:
        arr = np.asarray(du)
        if arr.dtype != np.uint8:
            raise ValueError(f'data unit must be bytes or a uint8 array, got dtype {arr.dtype}')
        data = arr.tobytes()
    if len(data) != DU_BYTES:
        raise ValueError(f'data unit must be {DU_BYTES} bytes, got {len(data)}')
    return data


class _Source:
    """One source's own (raw) view: its first copy of every key, before any conflict is applied."""
    __slots__ = ('keys', 'mask', 'complete', 'transport', 'sha256')

    def __init__(self, transport=None, sha256=None):
        self.keys = set()
        self.mask = {}            # counter -> bitmask of phases this source holds
        self.complete = 0         # groups with all three phases
        self.transport = transport
        self.sha256 = sha256


class GroupStore:
    """The merge rule above as a store that units can be added to one at a time (thread-safe, see above).

    keep_events=False releases events as drain_events() hands them over (see Retention above)."""

    def __init__(self, on_group_complete=None, keep_events=True):
        self._lock = threading.RLock()
        self._merged = {}         # (counter, phase) -> bytes; conflicted keys are removed
        self._conflicts = set()
        self._mask = {}           # counter -> bitmask of phases in the merged set
        self._complete = 0        # groups with all three phases in the merged set
        self._sources = {}        # source -> _Source, in registration order
        self._events = []
        self._drained = 0         # events[:_drained] were handed out by drain_events() (keep_events only)
        self._keep_events = keep_events
        self._on_complete = on_group_complete
        # arrival-order diagnostics (see the module docstring); updated under the lock
        self.conflict_log = []    # (counter, phase, source) for every add() that returned 'conflict'
        self.stats = dict(new=0, duplicate=0, conflict=0, agreed=0)   # 'agreed' is a subset of duplicate

    # ----------------------------------------------------------------- sources

    def register_source(self, source, transport=None, sha256=None):
        """Declare a source (add() does it implicitly). transport and sha256 are provenance for merge.json."""
        with self._lock:
            if source in self._sources:
                raise ValueError(f'source {source!r} is already registered')
            self._sources[source] = _Source(transport, sha256)

    @property
    def sources(self):
        with self._lock:
            return list(self._sources)

    # -------------------------------------------------------------------- add

    def add(self, source, counter, phase, du):
        """Offer one data unit from source; returns 'new', 'duplicate' or 'conflict' (see module doc)."""
        counter, phase = int(counter), int(phase)
        if phase not in PHASES:
            raise ValueError(f'phase must be 0, 1 or 2, got {phase}')
        if not 0 <= counter < 1 << 32:
            raise ValueError(f'counter must fit uint32, got {counter}')
        data = _as_bytes(du)                          # validated and copied: the store never aliases the caller's buffer
        with self._lock:
            return self._add(source, (counter, phase), data)

    def _add(self, source, key, data):
        counter, phase = key
        src = self._sources.get(source)
        if src is None:
            src = self._sources[source] = _Source()
        if key in src.keys:                           # within-source: first copy wins, the rest are ignored
            self.stats[DUPLICATE] += 1
            return DUPLICATE
        src.keys.add(key)
        m = src.mask.get(counter, 0) | 1 << phase
        src.mask[counter] = m
        if m == _FULL:
            src.complete += 1
        if key in self._conflicts:
            return self._conflict(source, key)
        held = self._merged.get(key)
        if held is None:
            self._merged[key] = data
            m = self._mask.get(counter, 0) | 1 << phase
            self._mask[counter] = m
            self.stats[NEW] += 1
            if m == _FULL:
                self._complete += 1
                self._events.append((counter, source))
                if self._on_complete is not None:     # last: the store is fully updated (see Callbacks)
                    self._on_complete(counter, source)
            return NEW
        if held == data:
            self.stats[DUPLICATE] += 1
            self.stats['agreed'] += 1
            return DUPLICATE
        del self._merged[key]                         # sources disagree: drop every copy, for good
        m = self._mask[counter]
        if m == _FULL:
            self._complete -= 1
        m &= ~(1 << phase)
        if m:
            self._mask[counter] = m
        else:
            del self._mask[counter]
        self._conflicts.add(key)
        return self._conflict(source, key)

    def _conflict(self, source, key):
        self.stats[CONFLICT] += 1
        self.conflict_log.append((key[0], key[1], source))
        return CONFLICT

    def add_many(self, source, counters, phases, du):
        """add() for each row, in row order. Returns the number of rows with each status."""
        tally = dict.fromkeys((NEW, DUPLICATE, CONFLICT), 0)
        for c, p, d in zip(counters, phases, du):
            tally[self.add(source, c, p, d)] += 1
        return tally

    def add_transport(self, transport, source=None):
        """Load a transport directory (read_transport_units) as one source; returns the source id.

        The provenance string in report() is str(Path(transport)), so 'dir/', './dir' and 'dir' all read 'dir'
        (merge_transports.py has always recorded it that way). source defaults to the same string.
        Registering the same source twice is an error."""
        transport = Path(transport)
        source = str(transport) if source is None else source
        if source in self._sources:
            raise ValueError(f'source {source!r} is already registered')
        counters, phases, du, digest = read_transport_units(transport)
        self.register_source(source, transport=str(transport), sha256=digest)
        self.add_many(source, counters, phases, du)
        return source

    @classmethod
    def from_transports(cls, transports, on_group_complete=None):
        """A store holding the given transport directories as sources 0, 1, 2, ... (in the order given).

        Integer source ids, so the same directory listed twice is two sources, as merge_transports.py
        always treated it."""
        store = cls(on_group_complete)
        for i, t in enumerate(transports):
            store.add_transport(t, source=i)
        return store

    # ------------------------------------------------------------------ events

    @property
    def events(self):
        """Group-complete events as (counter, source) in order: every one so far, or with keep_events=False
        the ones not yet drained. A copy. Advisory (see module doc)."""
        with self._lock:
            return list(self._events)

    def drain_events(self):
        """The events not yet returned by a previous drain_events() call, each returned exactly once
        (atomic with respect to add() and to other drains)."""
        with self._lock:
            n = len(self._events)
            new = self._events[self._drained:n]
            if self._keep_events:
                self._drained = n
            else:
                del self._events[:n]                  # handed over: release them
            return new

    # ---------------------------------------------------------------- accessors

    def __len__(self):
        with self._lock:
            return len(self._merged)

    def unit_count(self):
        """Units in the merged set (conflicted keys excluded)."""
        with self._lock:
            return len(self._merged)

    def has_unit(self, counter, phase):
        with self._lock:
            return (int(counter), int(phase)) in self._merged

    def get_unit(self, counter, phase):
        """The merged copy as a read-only uint8 array, or None if absent or conflicted."""
        with self._lock:
            data = self._merged.get((int(counter), int(phase)))
        return None if data is None else np.frombuffer(data, np.uint8)

    def is_complete(self, counter):
        """True if all three phases of the group are in the merged set NOW (see the module doc: a later
        source can still conflict and un-complete it)."""
        with self._lock:
            return self._mask.get(int(counter), 0) == _FULL

    def complete_group_count(self):
        with self._lock:
            return self._complete

    def complete_groups(self):
        """Sorted counters of the groups complete in the merged set now."""
        with self._lock:
            return sorted(c for c, m in self._mask.items() if m == _FULL)

    def conflicts(self):
        """Sorted list of (counter, phase) keys dropped because sources disagreed."""
        with self._lock:
            return sorted(self._conflicts)

    def source_unit_count(self, source):
        """Distinct keys the source supplied (its first copies), conflicted or not."""
        with self._lock:
            return len(self._sources[source].keys)

    def source_complete_group_count(self, source):
        """Groups for which the source alone supplied all three phases, conflicted or not."""
        with self._lock:
            return self._sources[source].complete

    def arrays(self):
        """(counters uint32 (N,), phases uint8 (N,), du uint8 (N, 716)) of the merged set, sorted by
        (counter, phase). Fresh arrays, a snapshot; the caller may modify them."""
        with self._lock:
            items = sorted(self._merged.items(), key=itemgetter(0))      # the bytes values are immutable
        counters = np.array([k[0] for k, _ in items], np.uint32)
        phases = np.array([k[1] for k, _ in items], np.uint8)
        if items:
            du = np.frombuffer(b''.join(d for _, d in items), np.uint8).reshape(len(items), DU_BYTES).copy()
        else:
            du = np.zeros((0, DU_BYTES), np.uint8)
        return counters, phases, du

    def report(self):
        """The merge.json content: per-source provenance and counts, then the merged totals."""
        with self._lock:
            inputs = [dict(transport=s.transport if s.transport is not None else str(src), sha256=s.sha256,
                           units=len(s.keys), complete_groups=s.complete) for src, s in self._sources.items()]
            return dict(inputs=inputs, merged_units=len(self._merged), conflicting_units_dropped=len(self._conflicts),
                        merged_complete_groups=self._complete)

    def write_transport(self, out):
        """Write the merged set as a transport directory: data_units.npz (counters uint32, phases uint8,
        du uint8 N x 716, sorted by counter and phase, np.savez_compressed) and merge.json (report(), whose
        sha256 is null for a source that did not come from a file). Creates out if needed; refuses to
        overwrite an existing data_units.npz or merge.json. Returns the report. The arrays and the report
        are one snapshot; the files are written outside the lock."""
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        for name in ('data_units.npz', 'merge.json'):
            if (out/name).exists():
                raise FileExistsError(f'{out/name} already exists')
        with self._lock:
            counters, phases, du = self.arrays()
            rep = self.report()
        np.savez_compressed(out/'data_units.npz', counters=counters, phases=phases, du=du)
        (out/'merge.json').write_text(json.dumps(rep, indent=1) + '\n')
        return rep
