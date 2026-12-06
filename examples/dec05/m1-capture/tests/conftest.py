"""pytest setup for the step-1 tests (ANALYSIS-SPEC 6.8, T1-T6, T15, T19, T23, T24).

The tests marked `devdata` use the Dec-4 development captures and the Dec-5 scout cells that the spec names (work/...), the Dream
binary and strace; they skip with the reason when an input is missing. They run the real timing pass (about 70 s for the five Dec-4
cells; set M1_STEP1_CACHE=<dir> to keep the strace logs between runs; the cache is only a speed-up, every use re-checks the sha256
of E against the fixture timing_E.csv). Nothing is written under a tracked directory."""
import csv
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
M1 = HERE.parent
REPO = M1.parents[2]
for p in (str(M1), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

DEV_CELLS = [
    'jl1edu-6140-20261204T220059Z', 'edo-6140-20261204T220757Z', 'edo-6140-20261204T214752Z',
    'jl1edu-6140-20261204T222105Z', 'edo-6140-20261204T222802Z']
WAV_DIR = REPO / 'work' / 'streams' / 'probe-2000' / 'iq'
RECEIPT_DIR = REPO / 'work' / 'dec04-pack' / 'iq-receipts'
RX_DIR = REPO / 'work' / 'reflabel' / 'keyed'
SCOUT_DIR = REPO / 'work' / 'm1-scout' / 'raw'
DREAM = REPO / 'build' / 'dream-src' / 'dream'
FIXTURES = M1 / 'results' / 'spec-evidence' / 'analysis'


def pytest_configure(config):
    config.addinivalue_line('markers', 'devdata: uses development captures, Dream and strace (slow)')


@pytest.fixture(scope='session')
def repo():
    return REPO


@pytest.fixture(scope='session')
def timing_fixture():
    with open(FIXTURES / 'timing_E.csv', newline='') as fh:
        return {r['cell']: r for r in csv.DictReader(fh)}


def _need_dev(cells):
    if shutil.which('strace') is None:
        pytest.skip('strace not installed')
    if not DREAM.is_file():
        pytest.skip('Dream binary missing')
    for c in cells:
        for path in (WAV_DIR / f'{c}.wav', RECEIPT_DIR / f'{c}.wav.json', RX_DIR / c / 'rx' / 'rf' / 'msc.bin',
                     RX_DIR / c / 'rx' / 'transport' / 'data_units.npz', RX_DIR / c / 'rx' / 'transport' / 'provenance.json'):
            if not path.is_file():
                pytest.skip(f'development input missing: {path}')


@pytest.fixture(scope='session')
def dev_timing(tmp_path_factory):
    """The real timing pass of the five Dec-4 cells: {stem: {'E', 'strace_log', 'msc', 'wav', 'status'}}."""
    from m1lib import arrival as ar
    _need_dev(DEV_CELLS)
    cache = os.environ.get('M1_STEP1_CACHE')
    root = Path(cache) if cache else tmp_path_factory.mktemp('timing')
    out = {}
    for c in DEV_CELLS:
        td = root / c
        wav = os.path.realpath(WAV_DIR / f'{c}.wav')
        if not (td / 'strace.log').is_file() or not (td / 'msc.bin').is_file():
            status = ar.run_timing_pass(str(REPO), wav, str(RX_DIR / c / 'rx'), str(td), 900)
            assert status['status'] == 'ok', status
        out[c] = dict(
            E=ar.parse_strace_file(str(td / 'strace.log'), wav, os.path.realpath(td / 'msc.bin')),
            strace_log=td / 'strace.log', msc=td / 'msc.bin', wav=wav)
    return out


@pytest.fixture(scope='session')
def dev_cells(dev_timing):
    """The five Dec-4 cells through the arrival chain (K2 receipt-linear map: no timing csv survives for Dec-4):
    {stem: CellArrival}, Kd resolved as in 2.4."""
    from m1lib import arrival as ar, cells as cl, clock as clk
    preps = {}
    for c in DEV_CELLS:
        ident = cl.parse_stem(c)
        receipt = cl.load_receipt(RECEIPT_DIR / f'{c}.wav.json')
        sel = clk.select_clock_map(receipt=receipt, rows=None, stamp=ident.stamp, wav_sample_pairs=receipt['sample_pairs'])
        state = cl.cold_pass_state(RX_DIR / c / 'rx')
        assert state.state == 'ok'
        t = state.transport
        rx = RX_DIR / c / 'rx'
        preps[c] = ar.prepare_cell(ar.CellInput(
            c, ident.site, ident.khz, t.counters, t.phases, t.du, t.provenance, str(rx / 'rf' / 'msc.bin'),
            receipt['sample_pairs'], clock=sel.clock, E=dev_timing[c]['E'],
            n_msc_records=(rx / 'rf' / 'msc.bin').stat().st_size // 732,
            msc_identity=ar.msc_identity(str(rx / 'rf' / 'msc.bin'), str(dev_timing[c]['msc']))))
    choices = ar.resolve_kd([(c, p.cell.site, p.cell.khz, p.own_kd_ns) for c, p in preps.items()])
    return {c: ar.finish_cell(preps[c], choices[c]) for c in DEV_CELLS}, preps


@pytest.fixture(scope='session')
def dev_pair(dev_cells):
    """The merged pair of the Dec-4 dry run (jl1edu 22:00:59 + edo 22:07:57), literal D."""
    from m1lib import merge as mg
    arrivals, _ = dev_cells
    pair = [arrivals['jl1edu-6140-20261204T220059Z'], arrivals['edo-6140-20261204T220757Z']]
    return pair, mg.merge_frequency(pair)
