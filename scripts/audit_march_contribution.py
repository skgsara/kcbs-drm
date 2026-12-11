"""Check the contributed March spectral observation against raw RF dumps, not a labelled feed.

The contributed dump is first passed to audit() from tail_fill_audit, which writes
OUT/contrib, including OUT/contrib/groups.npz. That file and the bundled groups file are
then handled alike. idle_keys() from kcbs_decode_fast gives their counters, keys, data
units and the value reported as complete_received_groups. assemble_frames() from
kcbs_decode_fast lays out the frames on a counter timeline that starts at the first
counter, at 50 frames per second. Only role-0 frames (slots 0, 4, 8, ...) are kept; all
other slots are erased.

Three variants are decoded at 16 kHz with decode_evs() from kcbs_decode_fast. The keyed
bytes are frame bytes 1, 4, ..., 31, the payload bytes 0, 3, ..., 30 after the mode byte.
candidate: the frames as assembled.
wrong_prefix_control: in the 15 role-0 frames of each group, the keyed bytes are XORed
with the group's ks[0..10] and with the ks[0..10] of the key row 50 places later,
wrapping round. This swaps in a wrong key prefix.
mode_matched_keyed_shuffle: each keyed byte column is shuffled among the role-0 frames
that have the same mode byte (generator seed 38 plus the mode).

band_summary() measures each variant in the windows 20-80 s and 100-220 s of the
timeline, with a Hann window. It gives rms_pcm, peak_hz (the strongest frequency in
100-7000 Hz), narrow_share (the share of the 100-7000 Hz power in 980-1020 Hz) and
narrow_rms_pcm. A window with less than 1 s of decoded samples raises ValueError. The
two group files are also compared on the counters they share.

Inputs:
--contribution PATH (required): the contributed raw RF dump, passed to audit() from
tail_fill_audit.
--bundled-groups PATH (required): the groups .npz of the bundled March capture.
--out OUT (required): output directory. A relative path is taken from the current
directory. It must not exist yet; the script creates it and any missing parents.

Outputs:
OUT/contrib/ is the output of audit() from tail_fill_audit, including groups.npz.
OUT/contributed_ROLE0_UNVERIFIED_16k.wav and OUT/bundled_ROLE0_UNVERIFIED_16k.wav are
the candidate decodes, mono 16-bit PCM at 16 kHz.
OUT/report.json has captures, with one entry for contributed and one for bundled. Each
entry has first_counter, last_counter, supplied_role0_frames, complete_received_groups,
seconds and spectra (each variant and window). The report then has
shared_idle_supported_counters, byte_identical (shared counters whose data units match
byte for byte), first_only_count (counters only in the contributed groups),
second_only_count (counters only in the bundled groups) and a note
that there is no satellite audio, feed identity or correspondence check.
The report is also printed as JSON. Temporary directories inside OUT hold the decoder
files and are removed after each capture.

Used by:
README.md, section "Audio evidence and limitations": it names this script as the
reproduction of the RF-only test of the contributed March spectral result.
"""
import argparse
import json
from pathlib import Path
import tempfile
import wave

import numpy as np

from kcbs_decode_fast import assemble_frames, decode_evs, idle_keys
from tail_fill_audit import audit

RATE = 16000
KEYED = 1 + np.arange(0, 32, 3)


def band_summary(pcm, t0, t1):
    audio = pcm[int(t0*RATE):int(t1*RATE)].astype(float)
    if len(audio) < RATE:
        raise ValueError('window does not contain decoded samples')
    w = np.hanning(len(audio))
    spectrum = np.abs(np.fft.rfft(audio*w))**2
    bins = np.fft.rfftfreq(len(audio), 1/RATE)
    speech_band = (bins > 100) & (bins < 7000)
    narrow = (bins > 980) & (bins < 1020)
    energy = spectrum[speech_band].sum()
    dominant = bins[speech_band][np.argmax(spectrum[speech_band])] if energy else None
    return dict(rms_pcm=round(float(np.sqrt(np.mean(audio**2))),3),
                peak_hz=round(float(dominant),4) if dominant is not None else None,
                narrow_share=round(float(spectrum[narrow].sum()/energy),6) if energy else None,
                narrow_rms_pcm=round(float(np.sqrt(2*spectrum[narrow].sum()/(len(w)*(w*w).sum()))),3))


def audit_decodes(archives, out):
    arrays = {}
    results = {}
    for name, path in archives.items():
        counters, keys, du, _, received = idle_keys(path)
        arrays[name] = (counters, du)
        first = int(counters[0]); offsets = counters-first
        frames, keep = assemble_frames(du, keys, offsets, int(offsets[-1])+1)
        keep &= np.arange(len(frames)) % 4 == 0
        rows = np.flatnonzero(keep)
        phase_matched = frames.copy()
        for mode in np.unique(frames[rows,0]):
            ids = rows[frames[rows,0] == mode]
            positions = np.ix_(ids, KEYED)
            phase_matched[positions] = np.random.default_rng(38 + int(mode)).permuted(frames[positions], axis=0)
        wrong = frames.copy()
        wrong[np.ix_(rows,KEYED)] ^= np.repeat(keys[:, :11] ^ np.roll(keys[:, :11],-50,axis=0),15,axis=0)
        variants = {'candidate':frames, 'wrong_prefix_control':wrong, 'mode_matched_keyed_shuffle':phase_matched}
        result = dict(first_counter=first, last_counter=int(counters[-1]), supplied_role0_frames=len(rows),
                      complete_received_groups=received, seconds=len(frames)/50, spectra={})
        with tempfile.TemporaryDirectory(dir=out) as temp:
            for label, part in variants.items():
                pcm = decode_evs(part, keep, RATE, Path(temp))
                result['spectra'][label] = {f'{a}-{b}s':band_summary(pcm,a,b) for a,b in ((20,80),(100,220))}
                if label == 'candidate':
                    with wave.open(str(out/f'{name}_ROLE0_UNVERIFIED_16k.wav'),'wb') as w:
                        w.setparams((1,2,RATE,0,'NONE','not compressed'))
                        w.writeframes(pcm.tobytes())
        results[name] = result
    (a, x), (b, y) = arrays.values()
    common, i, j = np.intersect1d(a,b,return_indices=True)
    match = int(np.count_nonzero((x[i]==y[j]).all(axis=(1,2))))
    return dict(captures=results, shared_idle_supported_counters=len(common), byte_identical=match,
                first_only_count=int(len(np.setdiff1d(a,b))), second_only_count=int(len(np.setdiff1d(b,a))),
                note='Measures the RF-derived EVS candidate. No satellite audio, feed identity or correspondence check.')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--contribution', required=True,type=Path)
    ap.add_argument('--bundled-groups', required=True,type=Path)
    ap.add_argument('--out', required=True,type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    audit([str(a.contribution)],a.out/'contrib')
    report = audit_decodes({'contributed':a.out/'contrib'/'groups.npz','bundled':a.bundled_groups}, a.out)
    (a.out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
