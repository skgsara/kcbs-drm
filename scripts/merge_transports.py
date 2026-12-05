#!/usr/bin/env python3
"""Merge the CRC-checked data units of several receiver transports into one transport, so that
keyed_listen.py --transport (and scheduled_listen.py through it) decodes the union of what two or
more receivers heard of the same broadcast.

    python scripts/merge_transports.py OUT_TRANSPORT IN_TRANSPORT [IN_TRANSPORT ...]

Each IN_TRANSPORT is a receive_drm_iq.py transport directory (data_units.npz with counters, phases,
du). Units are keyed by (counter, phase). A unit that two inputs both hold must be byte-identical:
every unit passed its own data-unit CRC, so a difference means a CRC false pass in one receiver, and
both copies are then dropped and counted. OUT_TRANSPORT gets data_units.npz (sorted by counter and
phase) and merge.json (inputs, their SHA-256, per-input and merged unit and complete-group counts).
Only data_units.npz is merged; the per-receiver estimator archives are not.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from group_store import GroupStore  # noqa: E402

# The rule lives in group_store.GroupStore (first copy wins within an input; differing copies across inputs
# are all dropped; the result does not depend on input order). keyed_listen.py --transport A --transport B
# applies the same store. The module docstring above is the usage text and is kept byte-for-byte.


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    out, ins = Path(sys.argv[1]), [Path(p) for p in sys.argv[2:]]
    out.mkdir(parents=True, exist_ok=False)
    rep = GroupStore.from_transports(ins).write_transport(out)
    print(json.dumps(rep, indent=1))


if __name__ == '__main__':
    main()
