# SPDX-License-Identifier: AGPL-3.0-only
"""Produce a local overlay from the three pinned OpenWebRX files."""

import argparse
from hashlib import sha256
from pathlib import Path

# Insertions follow the indicated one-based line of the exact input.
INSERTIONS = {
    "owrx/feature.py": (
        "318c6b60d41194929875ebeb079b8431552a90a0452946c34701ffc7059ea9f0",
        {
            87: '        "kcbs": ["kcbs"],\n',
            551: '''    def has_kcbs(self):
        """KCBS-2 requires a local kcbs-receiver with DRM demodulation."""
        from owrx.kcbs_probe import available
        return available()

''',
        },
    ),
    "owrx/modes.py": (
        "b0c9dffbd8b90d7138c367b93d86a0f2b1001b273f9303605b1bf2b49d68dd89",
        {136: '''        AnalogMode("kcbs", "KCBS-2", requirements=["kcbs"],
                   squelch=False, bandpass=Bandpass(-5000, 5000)),
'''},
    ),
    "owrx/dsp.py": (
        "b8118e7646252b40f5a587577328b7cfa47db709aa9c02aa3ff70acfd61ca594",
        {581: '''        elif demod == "kcbs":
            from owrx.kcbs_probe import available
            if not available():
                return None
            from csdr.chain.kcbs import Kcbs
            return Kcbs()
'''},
    ),
}


def overlay(host, output):
    files = {}
    for path, (expected, changes) in INSERTIONS.items():
        original = (host / path).read_bytes()
        if sha256(original).hexdigest() != expected:
            raise ValueError(f"unexpected OpenWebRX input: {path}")
        lines = original.splitlines(keepends=True)
        for index in sorted(changes, reverse=True):
            lines.insert(index, changes[index].encode())
        files[path] = b"".join(lines)
    for path in ("owrx/kcbs_probe.py", "csdr/chain/kcbs.py"):
        files[path] = Path(__file__).with_name(Path(path).name).read_bytes()
    output.mkdir()
    for path, data in files.items():
        dest = output / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    overlay(args.host, args.output)
