# SPDX-License-Identifier: AGPL-3.0-only
"""Produce a local overlay from the four pinned OpenWebRX+ files."""

import argparse
from hashlib import sha256
from pathlib import Path

# Insertions follow the indicated one-based line of the exact input.
INSERTIONS = {
    "owrx/feature.py": (
        "7606815d263d035eb5f255a3a4dd8f1e191b1b73e96b641507e332decb9f7a18",
        {
            96: '        "kcbs": ["kcbs"],\n',
            645: '''    def has_kcbs(self):
        """KCBS-2 requires a local kcbs-receiver with DRM demodulation."""
        from owrx.kcbs_probe import available
        return available()

''',
        },
    ),
    "owrx/modes.py": (
        "97d70c3a9bcecbcd6320712c024cbe68eebcd12f82a0c29407cccd42ba81f5fa",
        {159: '''        AnalogMode("kcbs", "KCBS-2", requirements=["kcbs"],
                   squelch=False, bandpass=Bandpass(-5000, 5000)),
'''},
    ),
    "owrx/dsp.py": (
        "bd6f333ead18f9a52351ae47165328e2d3b57ff03f3dff7135792df4987804f3",
        {649: '''        elif demod == "kcbs":
            from owrx.kcbs_probe import available
            if not available():
                return None
            from csdr.chain.kcbs import Kcbs
            return Kcbs()
'''},
    ),
    "htdocs/lib/MetaPanel.js": (
        "4dde25d32caace530492282457ed00d71315476c2307580e730904650315d990",
        {733: '    this.modes.push("KCBS");\n'},
    ),
}


def overlay(host, output):
    files = {}
    for path, (expected, changes) in INSERTIONS.items():
        original = (host / path).read_bytes()
        if sha256(original).hexdigest() != expected:
            raise ValueError(f"unexpected OpenWebRX+ input: {path}")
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
