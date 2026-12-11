"""Re-run the EVS error-flag discrimination test on a traced GCC build.

Builds the unmodified reference decoder with one added stderr trace line, then
compares November CRC-key-supported role-0 frames against same-mode wrong-key
controls and a genuine encoded-reference control. Decoder flags are a syntax
plausibility signal, not proof of codec identity or intelligibility.

The code in this file runs only the candidate frames and the wrong-key controls. It has no
encoded-reference step, and report.json has no entry for one.

The trace line goes into lib_dec/decoder.c once, before the comment "convert 'float' output
data to 'short'". For each frame it prints TRACE, the frame number, bfi, BER_detect, core and
codec_mode to stderr. gcc compiles the traced copy with every other .c file in lib_com and
lib_dec, with -O0 -std=gnu99 -fno-strict-aliasing and -lm, through wsl -d Ubuntu. The build
has a 900 s timeout.

The candidates are the counters whose crc_supported flags are set for all of ks[0..10]. Each
counter gives 15 role-0 words, one per phase and cycle. A word is the mode byte at data unit
offset 2 + cycle and the 32-byte payload at offset 7 + 131 * cycle. The 11 payload octets at
offsets 0, 3, ..., 30 are XORed with ks[0..10]. Each run of consecutive counters is one G.192
stream with 60 slots per counter. The role-0 words are good frames (0x6B21, 264 soft bits, 0x81
for 1 and 0x7F for 0). Every other slot is an erasure (0x6B20, length 0). The traced decoder
runs as EVS_dec_traced -q -no_delay_cmp 16, with a 300 s timeout per stream. A supplied frame
counts as flagged when bfi or BER_detect is nonzero.

In each wrong-key trial the 11 keyed octets of each counter get a second XOR with 11 random
bytes. The same bytes apply to all 15 words of that counter. The mode bytes are unchanged. The
random generator is numpy default_rng with seed 20261126.

Inputs:
--out DIR is required. It is the output directory, resolved against the repository root, and
it must not exist yet.
--controls N is the number of wrong-key trials per run of counters. The default is 8.
The script reads the decoder source in work/ref/evs/src/c-code (lib_com, lib_dec and lib_enc),
work/nov25_repeated_text/keys.npz (arrays crc_supported, counters and ks) and
work/nov25_decode_salvaged/groups.npz (arrays counters and du). Every candidate counter must be
in groups.npz. It needs NumPy, and gcc in an Ubuntu distribution under WSL.

Outputs:
The script creates DIR and a temporary flags_* directory inside it. That directory holds the
traced source, the response file, the binary and the .192 and .raw file of each decoder run. It
is deleted when the script ends. The script writes DIR/report.json with candidate_supplied,
candidate_flagged, wrong_key_trials, wrong_key_flagged_mean, wrong_key_flagged_per_trial, the
per-run detail and a note. It prints one JSON line when the build succeeds, then the report
without the detail. A failed build or decoder run raises RuntimeError with the last 3,000 or
1,500 characters of its stderr.

Used by:
No record under docs/ or examples/ cites this script.
"""
import argparse, json, re, shutil, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path
import numpy as np
from build_evs_gcc_independent import linux

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/'work/ref/evs/src/c-code'
STARTS = [7+131*c for c in range(5)]


def build_traced(tmp):
    src = (SRC/'lib_dec/decoder.c').read_bytes()
    anchor = b"            /* convert 'float' output data to 'short' */"
    assert src.count(anchor) == 1
    esc = bytes([92, 110])   # literal backslash-n inside the C string
    eol = bytes([10])        # end of the inserted C statement
    line = (b'fprintf(stderr,"TRACE,%ld,%d,%d,%d,%d' + esc + b'",frame,'
            b'(int)st->bfi,(int)st->BER_detect,(int)st->core,(int)st->codec_mode);' + eol)
    traced = src.replace(anchor, b'            ' + line + anchor)
    copy = tmp/'decoder_traced.c'
    copy.write_bytes(traced)
    files = [p for p in sorted((SRC/'lib_com').glob('*.c'))]
    files += [p for p in sorted((SRC/'lib_dec').glob('*.c')) if p.name != 'decoder.c']
    args = ['-O0','-std=gnu99','-fno-strict-aliasing']
    args += ['-I'+linux(SRC/s) for s in ('lib_com','lib_dec','lib_enc')]
    args += [linux(copy)]+[linux(p) for p in files]+['-lm','-o',linux(tmp/'EVS_dec_traced')]
    rsp = tmp/'traced.rsp'
    rsp.write_text('\n'.join('"'+a+'"' for a in args), encoding='utf-8')
    p = subprocess.run(['wsl','-d','Ubuntu','--','gcc','@'+linux(rsp)], capture_output=True, timeout=900)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors='replace')[-3000:])
    return tmp/'EVS_dec_traced'


def write_g192(path, frames, keep):
    with path.open('wb') as f:
        for b, good in zip(np.unpackbits(frames, axis=1), keep):
            if good:
                f.write(np.array([0x6b21,264],'<u2').tobytes())
                f.write(np.where(b,0x81,0x7f).astype('<u2').tobytes())
            else:
                f.write(np.array([0x6b20,0],'<u2').tobytes())


def decode_flags(binary, tmp, label, frames, keep):
    stream, raw = tmp/(label+'.192'), tmp/(label+'.raw')
    write_g192(stream, frames, keep)
    p = subprocess.run(['wsl','-d','Ubuntu','--',linux(binary),'-q','-no_delay_cmp','16',
                        linux(stream), linux(raw)], capture_output=True, timeout=300)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors='replace')[-1500:])
    rows = [list(map(int, m.split(','))) for m in
            re.findall(r'TRACE,([^\n]*)', p.stderr.decode(errors='replace'))]
    data = np.array(rows, dtype=int)
    assert len(data) == len(keep), (len(data), len(keep))
    bfi, ber = data[:,1], data[:,2]
    flagged = ((bfi != 0) | (ber != 0)) & keep
    return dict(label=label, supplied=int(keep.sum()), flagged=int(flagged.sum()),
                bfi=int((bfi[keep] != 0).sum()), ber=int((ber[keep] != 0).sum()),
                core_hist={int(k): int(v) for k, v in Counter(data[keep,3]).items()})


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument('--out', required=True)
    ap.add_argument('--controls', type=int, default=8)
    a = ap.parse_args(); out = (ROOT/a.out).resolve(); out.mkdir(parents=True, exist_ok=False)
    with np.load(ROOT/'work/nov25_repeated_text/keys.npz') as d:
        take = d['crc_supported'][:,:11].all(axis=1)
        counters, keys = d['counters'][take].astype(np.int64), d['ks'][take,:11].copy()
    with np.load(ROOT/'work/nov25_decode_salvaged/groups.npz') as d:
        ix = np.searchsorted(d['counters'], counters); assert np.array_equal(d['counters'][ix], counters)
        du = d['du'][ix].copy()
    payload = np.stack([du[:,p,s:s+32] for p in range(3) for s in STARTS], axis=1)
    payload[:,:,::3] ^= keys[:,None,:]
    mode = np.stack([du[:,p,2+c] for p in range(3) for c in range(5)], axis=1)
    runs = np.split(np.arange(len(counters)), np.flatnonzero(np.diff(counters) != 1)+1)
    rng = np.random.default_rng(20261126)
    results = {'candidate': [], 'wrong_key': []}
    with tempfile.TemporaryDirectory(prefix='flags_', dir=out) as td:
        tmp = Path(td)
        binary = build_traced(tmp)
        print(json.dumps(dict(build='traced gcc decoder from unmodified source', ok=True)), flush=True)
        for ids in runs:
            span = len(ids)*60
            keep = np.arange(span) % 4 == 0
            frames = np.zeros((span,33), np.uint8)
            frames[keep] = np.column_stack((mode[ids].reshape(-1), payload[ids].reshape(-1,32)))
            tag = f'{counters[ids[0]]}-{counters[ids[-1]]}'
            results['candidate'].append(decode_flags(binary, tmp, 'candidate_'+tag, frames, keep))
            for trial in range(a.controls):
                wrong = payload[ids].copy()
                wrong[:,:,::3] ^= rng.integers(0,256,(len(ids),1,11),dtype=np.uint8)
                bad = frames.copy()
                bad[keep] = np.column_stack((mode[ids].reshape(-1), wrong.reshape(-1,32)))
                results['wrong_key'].append(decode_flags(binary, tmp, f'wrongkey_{tag}_{trial}', bad, keep))
        supplied = sum(r['supplied'] for r in results['candidate'])
        summary = dict(candidate_supplied=supplied,
                       candidate_flagged=sum(r['flagged'] for r in results['candidate']),
                       wrong_key_trials=a.controls,
                       wrong_key_flagged_mean=round(sum(r['flagged'] for r in results['wrong_key'])/a.controls, 2),
                       wrong_key_flagged_per_trial=[sum(r['flagged'] for r in results['wrong_key'][i::a.controls])
                                                    for i in range(a.controls)],
                       detail=results,
                       note='Flags are a syntax signal only. Equal flag counts would mean the test '
                            'does not discriminate the key hypothesis.')
        (out/'report.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
        print(json.dumps({k: v for k, v in summary.items() if k != 'detail'}, indent=2), flush=True)


if __name__ == '__main__':
    main()
