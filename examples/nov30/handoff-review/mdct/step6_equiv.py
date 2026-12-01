"""Step 6: the two claimed equivalence classes, role 1 j10 in e0..e3 and role 2 j10 in 42/43.

Each variant = the claimed key with one j10 byte changed; exact STREAM decode with the probe
(history 43752488 role 0, then 60 frames; PCM bit-identical to EVS_dec -q -no_delay_cmp) at
48 kHz and 16 kHz.  Reported per variant vs the claimed decode: frame flags, which frames'
pulses / pulses_raw / other record fields change, PCM mean/max absolute difference over the
60 frames, the frames whose PCM changes, and the SNR of the difference.  Also: which of the 256
j10 values leave every HQ pulse of the role unchanged (the step-4 'same' set) and the PCM
distance of each of those.
   python3 work/handoff-check/mdct/step6_equiv.py
"""
import numpy as np
from common import Setup, PulseProbe, dump_json, KEYED
from pulse import REC_DTYPE

SKIP = {'pulses', 'pulses_raw', 'flags'}
FIELDS = [n for n in REC_DTYPE.names if n not in SKIP and not n.startswith('pad')]


def decode(pp, S, mask, rate):
    pp.init(rate)
    plain = S.fr.copy()
    for r in range(4):
        for j in range(11):
            plain[r::4, 1 + KEYED[j]] ^= mask[r, j]
    pp.stream(S.hist, S.hgood, pcm=False)
    rec, pcm = pp.stream(plain, None, pcm=True)
    return rec, pcm


def compare(S, rec0, pcm0, rec, pcm):
    d = {}
    P0, P = rec0['pulses'], rec['pulses']
    d['frames_pulses_differ'] = [int(f) for f in np.where((P0 != P).any(1))[0]]
    d['bins_pulses_differ'] = int((P0 != P).sum())
    d['frames_pulses_raw_differ'] = [int(f) for f in np.where((rec0['pulses_raw'] != rec['pulses_raw']).any(1))[0]]
    fd = {}
    for n in FIELDS:
        a, b = rec0[n], rec[n]
        diff = (a != b) if a.ndim == 1 else (a != b).reshape(len(a), -1).any(1)
        if diff.any():
            fd[n] = [int(f) for f in np.where(diff)[0]]
    d['record_fields_differ'] = fd
    x0, x = pcm0.astype(np.float64), pcm.astype(np.float64)
    e = x - x0
    d['pcm_mean_abs_diff'] = round(float(np.abs(e).mean()), 3)
    d['pcm_max_abs_diff'] = int(np.abs(e).max())
    d['pcm_frames_differ'] = [int(f) for f in np.where((e != 0).any(1))[0]]
    d['pcm_identical'] = bool((e == 0).all())
    sig = (x0**2).sum()
    d['snr_db_of_difference'] = round(float(10*np.log10(sig/(e**2).sum())), 2) if (e != 0).any() else None
    d['flags'] = dict(bfi_out=int((rec['bfi_out'] != 0).sum()), ber_detect=int((rec['ber_detect'] != 0).sum()),
                      clip_frames=int((rec['clip_count'] != 0).sum()))
    return d


def main():
    out = {}
    with PulseProbe() as pp:
        S = Setup(pp)
        base = S.M.copy()
        for rate in (48000, 16000):
            rec0, pcm0 = decode(pp, S, base, rate)
            res = dict(claimed_flags=dict(bfi_out=int((rec0['bfi_out'] != 0).sum()),
                                          ber_detect=int((rec0['ber_detect'] != 0).sum()),
                                          clip_frames=int((rec0['clip_count'] != 0).sum())))
            for r, vals in ((1, [0xe0, 0xe1, 0xe2, 0xe3]), (2, [0x42, 0x43])):
                for v in vals:
                    if v == base[r, 10]:
                        continue
                    m = base.copy()
                    m[r, 10] = v
                    rec, pcm = decode(pp, S, m, rate)
                    res['role%d_j10_%02x' % (r, v)] = c = compare(S, rec0, pcm0, rec, pcm)
                    print(rate, 'role', r, 'j10 %02x vs %02x' % (v, base[r, 10]), 'pulses differ in frames',
                          c['frames_pulses_differ'], 'fields', list(c['record_fields_differ']), 'PCM mean/max',
                          c['pcm_mean_abs_diff'], c['pcm_max_abs_diff'], 'frames', c['pcm_frames_differ'],
                          'SNR', c['snr_db_of_difference'], c['flags'], flush=True)
            # all 256 j10 values: which leave the role's HQ pulses unchanged, and their PCM distance
            if rate == 48000:
                for r in (1, 2):
                    same, dist = [], {}
                    hq = S.hq_frames(r)
                    for v in range(256):
                        m = base.copy()
                        m[r, 10] = v
                        rec, pcm = decode(pp, S, m, rate)
                        if np.array_equal(rec['pulses'][hq], rec0['pulses'][hq]):
                            same.append(v)
                            dist['%02x' % v] = dict(pcm_mean_abs_diff=round(float(np.abs(pcm.astype(float) - pcm0).mean()), 3),
                                                    pcm_max_abs_diff=int(np.abs(pcm.astype(int) - pcm0).max()),
                                                    frames=[int(f) for f in np.where((pcm != pcm0).any(1))[0]],
                                                    flagged=int(((rec['bfi_out'] != 0) | (rec['ber_detect'] != 0)).sum()))
                    res['role%d_j10_same_hq_pulses' % r] = dict(values=['%02x' % v for v in same], pcm=dist)
                    print('role', r, 'j10 values with identical HQ pulses:', ['%02x' % v for v in same], flush=True)
            out['rate%d' % rate] = res
    dump_json('step6_equiv.json', out)


if __name__ == '__main__':
    main()
