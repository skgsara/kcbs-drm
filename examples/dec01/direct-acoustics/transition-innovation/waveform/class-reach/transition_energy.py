"""Stock-check the observed part of TRANSITION first-subframe energy signalling."""
import collections
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.io import wavfile

from measure import COHORT, FIELD, HERE, ROOT, TRANSFER, checked, digest, observation, rawhash, read
from evs_direct_acoustics import ENERGY_DB_4BIT
from igf import interval, previous_core

SOURCE = ROOT / "work/ref/evs/src/c-code"


def domain(words, mask):
    selected = mask[:,0] & ((words[:,0] & 0xfc) == 0x60)
    two_bits = selected & (words[:,0] >= 0x62) & mask[:,6]
    low = np.where(two_bits, (words[:,6] & 3) << 2, 0)
    high = low + np.where(two_bits, 3, 15)
    return selected, low, high


def native_fields(name, seal):
    source = seal["native_sources"][name]
    meta = source["inputs"]
    words, mask, _ = observation(checked(ROOT / meta["direct"]["path"], meta["direct"]["sha256"]),
                                 meta["first"], source["arms"]["received"]["samples"] // 640)
    mode, low, high = domain(words, mask)
    assert not mask[:,1::3].any()
    widths = ENERGY_DB_4BIT[high[mode]] - ENERGY_DB_4BIT[low[mode]]
    summary = dict(direct=meta["direct"], transitions=int(mode.sum()),
                   index_sets=dict(sorted(collections.Counter(f"{a}-{b}" for a,b in zip(low[mode],high[mode])).items())),
                   median_db_width=float(np.median(widths)))
    return summary, words, mask, mode, low, high


def observer(scratch):
    units = [p for part in ("lib_com", "lib_dec") for p in sorted((SOURCE / part).glob("*.c"))]
    exe = scratch / "observer"
    includes = ["-I"+str(SOURCE / part) for part in ("lib_com","lib_enc","lib_dec")]
    wrap = "-Wl,--wrap=read_indices,--wrap=get_next_indice,--wrap=Es_pred_dec,--wrap=IGFDecReadLevel"
    subprocess.run(["gcc","-std=gnu99","-O0","-fno-strict-aliasing",*includes,*units,
                    HERE / "energy_probe.c",wrap,"-lm","-o",exe],check=True)
    return exe


def stock_check(name, scratch, exe, native):
    group, pin, _ = COHORT[name]
    directory = FIELD / group
    stream = directory / ("speech.192" if name == "kss" else "forced/speech.192")
    stock = read(checked(directory / "frozen.json",pin))["files"]["stock"]
    rate, target = wavfile.read(checked(directory / stock["path"],stock["sha256"]),mmap=True)
    assert rate == 32000 and target.dtype == np.int16
    fresh = scratch / "stock.pcm"
    out = subprocess.run([exe,"-q","32",stream,fresh],capture_output=True,check=True)
    assert digest(fresh) == rawhash(target)
    summary,words,mask,mode,low,high = native
    starts = collections.defaultdict(collections.Counter)
    checked_rows = set()
    igf_rows = set()
    for line in out.stderr.decode(errors="replace").splitlines():
        if line.startswith("TCX_FIRST_IGF "):
            fi, observed, factor = (int(v) for v in line.split()[1:])
            assert fi not in igf_rows and mask[fi,0] and words[fi,0] == observed
            prev = previous_core(int(words[fi-1,0])) if fi and mask[fi-1,0] else None
            lo, hi = interval(words[fi],mask[fi],prev)
            assert lo <= factor <= hi
            igf_rows.add(fi)
            continue
        if not line.startswith("TRANSITION_ENERGY "):
            continue
        fi, observed, start, width, index = (int(v) for v in line.split()[1:6])
        assert fi not in checked_rows and mode[fi] and words[fi,0] == observed
        assert width == 4 and low[fi] <= index <= high[fi]
        assert abs(float(line.split()[6]) - ENERGY_DB_4BIT[index]) < .00001
        expected = (54,) if observed >= 0x62 else (56,57)
        assert start in expected
        checked_rows.add(fi)
        starts[f"{observed:02x}"][start] += 1
    assert len(checked_rows) == summary["transitions"]
    assert len(igf_rows) == int((mask[:,0] & (words[:,0]>=0xfc)).sum())
    return dict(rows=len(checked_rows), igf_indices_checked=len(igf_rows), starts=dict(starts), stock=stock, stock_pcm=digest(fresh),
                serial_sha256=digest(stream))


def main():
    seal = read(TRANSFER / "forecasts.json")
    output = {}
    with TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        exe = observer(scratch)
        for name in ("kss","fleurs","nov28"):
            fields = native_fields(name,seal)
            output[name] = fields[0]
            if name in COHORT:
                output[name]["stock_validation"] = stock_check(name,scratch,exe,fields)
    evidence = dict(code=digest(Path(__file__)), probe=digest(HERE / "energy_probe.c"), igf_bounds=digest(HERE/"igf.py"),
                    normative={str(p.relative_to(SOURCE)):digest(p) for p in
                               (SOURCE/"lib_dec/acelp_core_dec.c",SOURCE/"lib_dec/gain_dec.c",
                                SOURCE/"lib_dec/transition_dec.c",SOURCE/"lib_com/rom_com.c")},
                    sources=output)
    (HERE/"transition-energy.json").write_text(json.dumps(evidence,indent=2)+"\n")


if __name__ == "__main__":
    main()
