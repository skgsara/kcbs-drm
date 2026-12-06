"""Synthetic builders shared by the step-1 tests. Everything here constructs inputs; no expected value of a test is taken from
the m1lib code under test."""
import json
import struct
from pathlib import Path

import numpy as np

M1 = Path(__file__).resolve().parents[1]
FIXTURES = M1 / 'results' / 'spec-evidence' / 'analysis'


def fixture_json(name):
    return json.loads((FIXTURES / name).read_text())


def du_bytes(seed):
    """A 716-byte data unit that is a function of seed (distinct seeds give distinct bytes)."""
    return bytes(((seed * 7 + i * 13 + (i >> 3)) & 0xFF) for i in range(716))


class Src:
    """A duck-typed merge source (what arrival.CellArrival provides): stem, site, counters, phases, du, t_a, tier."""

    def __init__(self, stem, site, units):
        """units: [(counter, phase, t_a_ns, du bytes or int seed, tier code 1..3 (default 2))] in file order."""
        self.stem, self.site = stem, site
        self.counters = np.array([u[0] for u in units], dtype=np.int64)
        self.phases = np.array([u[1] for u in units], dtype=np.uint8)
        self.t_a = np.array([u[2] for u in units], dtype=np.int64)
        self.du = np.array([np.frombuffer(du_bytes(u[3]) if isinstance(u[3], int) else u[3], np.uint8) for u in units],
                           dtype=np.uint8).reshape(len(units), 716)
        self.tier = np.array([u[4] if len(u) > 4 else 2 for u in units], dtype=np.uint8)


# ---------------------------------------------------------------------------------------------------- strace lines

def strace_open(pid, wav, fd=3, cwd='/work'):
    return f'{pid} openat(AT_FDCWD<{cwd}>, "{wav}", O_RDONLY) = {fd}<{wav}>'


def strace_read(pid, path, n, ret=None, fd=3):
    return f'{pid} read({fd}<{path}>, ""..., {n}) = {n if ret is None else ret}'


def strace_pread(pid, path, n, off, ret=None, fd=3):
    return f'{pid} pread64({fd}<{path}>, ""..., {n}, {off}) = {n if ret is None else ret}'


def strace_lseek(pid, path, off, whence, result, fd=3):
    return f'{pid} lseek({fd}<{path}>, {off}, {whence}) = {result}'


def strace_write(pid, path, n, ret=None, fd=4):
    return f'{pid} write({fd}<{path}>, ""..., {n}) = {n if ret is None else ret}'


def probe_open_block(pid, wav, probe, sample_bytes_total):
    """The real per-open pattern of Dream on the wav (fixture strace_probe.json, T2): 44 header bytes in reads of
    12, 4, 4, 2, 2, 4, 4, 2, 2, 4, 4 interleaved with lseek(fd, 0, SEEK_CUR), then lseek(fd, size, SEEK_CUR) = size + 44,
    two more lseek(fd, 0, SEEK_CUR), lseek(fd, 44, SEEK_SET) = 44, a 4-byte read, lseek(fd, 44, SEEK_SET) = 44."""
    lines = [strace_open(pid, wav)]
    seq = probe['seek_pattern_per_open']
    reads = [12, 4, 4, 2, 2, 4, 4, 2, 2, 4, 4]
    # read/seek interleave of the real log: r12 s r4 r4 s r2 r2 r4 r4 r2 r2 s r4 r4 s s(probe) s s s(44) r4 s(44)
    lines.append(strace_read(pid, wav, 12))
    lines.append(strace_lseek(pid, wav, 0, 'SEEK_CUR', 12))
    lines.append(strace_lseek(pid, wav, 0, 'SEEK_CUR', 12))
    lines += [strace_read(pid, wav, 4), strace_read(pid, wav, 4)]
    lines.append(strace_lseek(pid, wav, 0, 'SEEK_CUR', 20))
    lines += [strace_read(pid, wav, n) for n in (2, 2, 4, 4, 2, 2)]
    lines.append(strace_lseek(pid, wav, 0, 'SEEK_CUR', 36))
    lines += [strace_read(pid, wav, 4), strace_read(pid, wav, 4)]
    lines.append(strace_lseek(pid, wav, 0, 'SEEK_CUR', 44))
    lines.append(strace_lseek(pid, wav, 0, 'SEEK_CUR', 44))
    lines.append(strace_lseek(pid, wav, sample_bytes_total, 'SEEK_CUR', sample_bytes_total + 44))
    lines.append(strace_lseek(pid, wav, 0, 'SEEK_CUR', sample_bytes_total + 44))
    lines.append(strace_lseek(pid, wav, 0, 'SEEK_CUR', sample_bytes_total + 44))
    lines.append(strace_lseek(pid, wav, 44, 'SEEK_SET', 44))
    lines.append(strace_read(pid, wav, 4))
    lines.append(strace_lseek(pid, wav, 44, 'SEEK_SET', 44))
    assert sum(reads) == 44 and probe['openat_count_of_wav'] == 4 and len(seq) == 13
    return lines


# ---------------------------------------------------------------------------------------------------- wav, receipt

def write_wav(path, sample_pairs, fill=0):
    """A real PCM stereo 16-bit 48 kHz wav of sample_pairs pairs (a few kB in a tmp dir)."""
    n = sample_pairs * 4
    header = (b'RIFF' + struct.pack('<I', 36 + n) + b'WAVEfmt ' + struct.pack('<IHHIIHH', 16, 1, 2, 48000, 192000, 4, 16)
              + b'data' + struct.pack('<I', n))
    path.write_bytes(header + bytes([fill]) * n)
    return path


def synth_rows(n_pairs, *, ppm=12.0, noise_us=10.0, seed=1, step_ns=0, step_frac=0.5, untimestamped_first=0,
               base_ns=1_796_000_000_000_000_000):
    """A synthetic packet timing csv (rows of 360, 360, 240 samples) for a clock running at 48 kHz * (1 + ppm 1e-6) with a
    uniform noise of +-noise_us per packet and an optional step of step_ns at step_frac of the cell. Returns (rows, truth,
    step_sample, base_ns) where truth(s) is the true time of sample s as float ns RELATIVE to base_ns and step_sample is the
    first sample after the step (None without a step)."""
    rng = np.random.default_rng(seed)
    pattern = (360, 360, 240)
    rows, s, i = [], 0, 0
    while s < n_pairs:
        n = min(pattern[i % 3], n_pairs - s)
        rows.append([s, n])
        s += n
        i += 1
    step_packet = int(len(rows) * step_frac) if step_ns else None
    step_sample = rows[step_packet][0] if step_ns else None

    def truth(x):
        t = x * 1e9 / 48000.0 * (1.0 + ppm * 1e-6)
        if step_ns and x >= step_sample:
            t += step_ns
        return t

    out = []
    for j, (s0, n) in enumerate(rows):
        if j < untimestamped_first:
            out.append((s0, n, None))
        else:
            off = truth(s0) + rng.uniform(-noise_us, noise_us) * 1e3
            out.append((s0, n, base_ns + int(round(off))))
    return out, truth, step_sample, base_ns
