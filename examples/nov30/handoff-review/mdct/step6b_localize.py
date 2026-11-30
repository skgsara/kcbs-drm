"""Step 6b: where do the low j10 bits act?  Diagnostic only (a real mask byte is shared by all
15 frames of the role): apply the alternative j10 value to the role's frames of cycles 0..5
only (GSC / ACELP / transition frames) or of cycles 6..14 only (the LR-MDCT frames) and
compare the 48 kHz STREAM PCM with the claimed decode.
   python3 work/handoff-check/mdct/step6b_localize.py
"""
import numpy as np
from common import Setup, PulseProbe, dump_json, KEYED


def decode(pp, S, plain):
    pp.init(48000)
    pp.stream(S.hist, S.hgood, pcm=False)
    return pp.stream(plain, None, pcm=True)


def main():
    out = {}
    with PulseProbe() as pp:
        S = Setup(pp)
        rec0, pcm0 = decode(pp, S, S.plain)
        for r, alt in ((1, [0xe0, 0xe1, 0xe2]), (2, [0x42])):
            for v in alt:
                for name, cyc in (('cycles0_5', range(0, 6)), ('cycles6_14', range(6, 15)), ('all', range(15))):
                    p = S.plain.copy()
                    for c in cyc:
                        p[4*c + r, 1 + KEYED[10]] ^= S.M[r, 10] ^ v
                    rec, pcm = decode(pp, S, p)
                    e = pcm.astype(float) - pcm0
                    fr = np.where((e != 0).any(1))[0]
                    hqf = S.hq_frames(r)
                    k = 'role%d_j10_%02x_%s' % (r, v, name)
                    out[k] = dict(pcm_mean_abs_diff=round(float(np.abs(e).mean()), 3), pcm_max_abs_diff=int(np.abs(e).max()),
                                  first_frame=int(fr[0]) if len(fr) else None, n_frames=int(len(fr)),
                                  hq_pulses_identical=bool(np.array_equal(rec['pulses'][hqf], rec0['pulses'][hqf])),
                                  hq_records_identical=bool(all(np.array_equal(rec[n][hqf], rec0[n][hqf]) for n in rec.dtype.names)),
                                  flagged=int(((rec['bfi_out'] != 0) | (rec['ber_detect'] != 0)).sum()))
                    print(k, out[k], flush=True)
    dump_json('step6b_localize.json', out)


if __name__ == '__main__':
    main()
