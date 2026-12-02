"""Check 0xFA switch-codebook tracks against stock and measure broadcast eligibility."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
from check_evs_origin import PROJECTED_OCTETS
from evs_direct_hq_switch import switch_tracks
from build_mask_benchmark import read_g192


def generate(run, encoder):
    rng = np.random.default_rng(22301)
    rate = 32000
    segments = []
    for episode in range(72):
        t = np.arange(32000) / rate
        fr = rng.uniform(83, 237)
        voiced = (np.sin(2*np.pi*fr*t) + 0.4*np.sin(2*np.pi*2*fr*t) +
                  0.3*np.sin(2*np.pi*6*fr*t)) * np.minimum(1,t/0.01) * np.square(np.sin(2*np.pi*2.5*t))
        noise = rng.normal(size=len(t))
        if episode % 3 == 0:
            x = (voiced + 0.05*noise)
        elif episode % 3 == 1:
            x = np.zeros(len(t))
            for f in [fr*2**(k/12) for k in (0,4,7,11,14)]:
                for h in range(1,16,2):
                    x += np.sin(2*np.pi*h*f*t + rng.uniform(0,2*np.pi)) / h
            x = 0.3*x + 0.16*noise*np.exp(-np.mod(t,0.23)*60)
        else:
            x = (noise*np.exp(-np.mod(t,0.101)*55) + 0.35*np.sin(2*np.pi*880*t)*np.cos(2*np.pi*19*t))
        segments.append(x)
    audio = np.concatenate(segments)
    pcm = run / 'authored.pcm'
    np.clip(audio*7500,-32768,32767).astype('<i2').tofile(pcm)
    stream = run / 'authored.192'
    options = ['-q','-max_band','SWB','13200','32',str(pcm)]
    with (run / "encoder.log").open("w") as log:
        subprocess.run([encoder, *options, stream], stdout=log, stderr=subprocess.STDOUT, check=True)
    return stream


def stock(root, run, stream):
    src = run / "src"
    shutil.copytree(root, src)
    p = src / "lib_dec/inov_dec.c"
    s = p.read_text()
    mark = "    cb_shape( 1, 1, 0, sharpFlag"
    if s.count(mark) != 1:
        raise ValueError("unexpected stock inov_dec.c")
    s = s.replace(mark, '''    if (st->next_bit_pos == 246) {
        fprintf(stderr,"HQOBS %ld",frame);
        int q; for(q=0;q<64;q++) fprintf(stderr," %d",(int)code[q]);
        fprintf(stderr,"\\n");
    }
''' + mark)
    p.write_text("#include <stdio.h>\nextern long frame;\n" + s)
    with (run/"build.log").open("w") as f:
        subprocess.run(["make","-j4","EVS_dec","OPTIM=0","DEBUG=0"],cwd=src,check=True,stdout=f,stderr=subprocess.STDOUT)
    log = run / "decoder.log"
    with log.open("w") as f:
        subprocess.run([src/"EVS_dec","-q","-no_delay_cmp","16",stream,run/"out.pcm"],stdout=subprocess.DEVNULL,stderr=f,check=True)
    words, good = read_g192(stream)
    known = np.zeros_like(words, bool)
    known[:, PROJECTED_OCTETS] = good[:,None]
    pulses, tracks = switch_tracks(words, known)
    checked = {}
    for line in log.read_text().splitlines():
        if line.startswith("HQOBS "):
            _, index, *samples = line.split()
            index = int(index)
            if tracks[index].any():
                if index in checked:
                    raise ValueError("ambiguous stock trace at frame")
                checked[index] = np.asarray(samples, np.int8)
    if not checked or set(checked) != set(np.flatnonzero(tracks.any(axis=1))):
        raise ValueError("missing stock observations")
    for frame, expected in checked.items():
        available = np.tile(tracks[frame],16)
        np.testing.assert_array_equal(pulses[frame, available], expected[available])
    poisoned = words.copy()
    poisoned[~known] ^= 255
    other, mask = switch_tracks(poisoned, known)
    np.testing.assert_array_equal(other, pulses)
    np.testing.assert_array_equal(mask, tracks)
    # Remove each required field separately at a known positive word.
    frame = min(checked)
    for octet, expected_tracks in ((26, [3]), (27, [3]), (29, [0]), (30, []), (0, [])):
        partial = known[frame].copy()
        partial[octet] = False
        _, available = switch_tracks(words[frame], partial)
        np.testing.assert_array_equal(np.flatnonzero(available), expected_tracks)
    return dict(frames=len(words), stream_sha256=sha256(stream.read_bytes()).hexdigest(),
                eligible_slots=len(checked), checked_tracks=int(tracks.sum()),
                checked_samples=int(16*tracks.sum()), occupied_samples=int(np.count_nonzero(pulses)),
                signed_unit_pulses=int(np.abs(pulses).sum()))


def field(projection):
    with np.load(projection, allow_pickle=False) as z:
        words, known, ticks = (z[k] for k in ("direct_octets","direct_octet_mask","ticks"))
    pulses, tracks = switch_tracks(words, known)
    mode = words[...,0]
    hq = known[...,0] & (mode >= 0xf8) & (mode <= 0xfb)
    rows, slots = np.nonzero(tracks.any(axis=2))
    f8 = known[...,0] & (mode == 0xf8)
    r,s = np.nonzero(f8)
    absolute_slot = 20*ticks[r] + s
    runs = np.split(absolute_slot, np.where(np.diff(absolute_slot) != 1)[0]+1) if len(r) else []
    return dict(longest_observed_f8_run=max((len(run) for run in runs), default=0), modes={f"{m:02X}":int(np.count_nonzero(hq & (mode==m))) for m in range(248,252)},
                tracks_by_number=tracks.sum(axis=(0,1)).tolist(), known_samples=int(tracks.sum())*16,
                occupied_samples=int(np.count_nonzero(pulses)), signed_unit_pulses=int(np.abs(pulses).sum()),
                coordinates=[[int(ticks[r]), int(s)] for r,s in zip(rows,slots)])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--control", type=Path, help="reuse an existing authored G.192 stream")
    p.add_argument("--encoder", type=Path, default=ROOT/"work/evs_gcc_independent/EVS_cod")
    p.add_argument("--stock", type=Path, default=ROOT/"work/ref/evs/src/c-code")
    p.add_argument("--projection", type=Path, nargs="*", default=[])
    a = p.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    stream = a.control.resolve() if a.control else generate(out, a.encoder)
    result = dict(stock=stock(a.stock,out,stream), fields=[field(x) for x in a.projection])
    (out/"result.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
