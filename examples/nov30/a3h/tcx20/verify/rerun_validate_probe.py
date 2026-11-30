"""VERIFIER COPY of scripts/validate_probe.py; output to verify/. Otherwise unchanged."""
"""Probe validation: (a) STREAM PCM == stock EVS_dec PCM, bit for bit; (b) LIGHT (each frame
from reset) == STREAM for every probe field of every TCX20 frame; (c) layout summary.
Writes results/validate_probe.json."""
import subprocess, sys, tempfile, time
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from common import *  # noqa
from evs_candidates import write_g192

FIELDS = [f for f in REC_DTYPE.names if f not in ('bfi_out', 'ber_detect', 'next_bit_pos', 'clip_count',
                                                  'last_core_out', 'flags', 'codec_mode', 'core', 'bwidth')]


def main():
    t0 = time.time()
    out = dict(streams={}, fields_compared=FIELDS)
    with TcxProbe(rate=48000) as tp:
        for pool, name in [('eval', 'nov27-programme'), ('eval', 'librivox-ko-hyun-01'), ('prior', 'wjs-07-wellside')]:
            fr, path = load_source(pool, name)
            fr = fr[:1500]
            tp.reset_stream()
            rec, pcm = tp.stream(fr)
            with tempfile.TemporaryDirectory() as tmp:
                g = Path(tmp)/'in.192'; raw = Path(tmp)/'out.pcm'
                write_g192(g, fr)
                subprocess.run([str(EVS_DEC), '-q', '-no_delay_cmp', '48', str(g), str(raw)], check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                ref = np.fromfile(raw, '<i2')
            same_pcm = bool(ref.size == pcm.size and np.array_equal(ref, pcm.reshape(-1)))
            tcx = is_tcx20(fr)
            lrec = tp.light(fr)
            k = rec['kind']
            mism = {}
            for f in FIELDS:
                a, b = rec[f][tcx], lrec[f][tcx]
                bad = ~np.all((a == b).reshape(a.shape[0], -1), axis=1)
                if bad.any():
                    mism[f] = int(bad.sum())
            out['streams'][name] = dict(
                npz=str(path.relative_to(ROOT)), npz_sha256=sha256(path), frames=int(len(fr)),
                tcx20_frames=int(tcx.sum()), stream_kind1_on_tcx20=int((k[tcx] == 1).sum()),
                kind1_on_non_tcx20=int((k[~tcx] == 1).sum()), pcm_samples=int(pcm.size),
                stream_pcm_equals_EVS_dec=same_pcm, light_vs_stream_field_mismatches=mism,
                light_equals_stream_all_fields=not mism,
                ber_prm_on_tcx20=int((rec['ber_prm'][tcx] != 0).sum()))
            print(name, out['streams'][name], flush=True)
    out['evs_dec_sha256'] = sha256(EVS_DEC)
    out['probe_sha256'] = sha256(OUT/'probe/tcx_probe')
    out['seconds'] = round(time.time() - t0, 1)
    jdump(out, Path(__file__).resolve().parent/'rerun_validate_probe.json')


if __name__ == '__main__':
    main()
