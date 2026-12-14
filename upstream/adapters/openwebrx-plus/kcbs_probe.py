# SPDX-License-Identifier: AGPL-3.0-only
"""Probe the separate receiver without importing the host DSP stack."""

import re
import subprocess


def available(program="kcbs-receiver"):
    """Only the demodulator is required. Keys and a codec are optional."""
    try:
        probe = subprocess.run(
            [program, "--version"], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3, check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    first = probe.stdout.partition(b"\n")[0]
    return re.fullmatch(
        rb"kcbs-receiver [0-9]+\.[0-9]+\.[0-9]+; keys: (yes|no); evs: (yes|no); demod: yes",
        first,
    ) is not None
