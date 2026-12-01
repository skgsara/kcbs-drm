"""Steps 1-2: decode 43752489 under the claimed key and recompute the handoff's pure-MDCT
continuity numbers.   python3 work/handoff-check/mdct/step12_decode_stat.py"""
import numpy as np
from common import (Setup, PulseProbe, HQ_CYC, dump_json, mdct_cos, decode_role, sha256, DUMP, KEYS,
                    np as _np)  # noqa: F401

CLAS = {0: 'NORMAL', 1: 'TRANSIENT', 2: 'HARMONIC', -1: 'n/a'}
HANDOFF = {'R0->R1': 0.8508, 'R1->R2': 0.8533, 'R2->R3': 0.8499, 'R3[c14]->n0': 0.8974}


def main():
    out = dict(inputs=dict(dump=str(DUMP), dump_sha256=sha256(DUMP), keys=str(KEYS), keys_sha256=sha256(KEYS)))
    with PulseProbe() as pp:
        S = Setup(pp)
        out['ks16'] = S.ks16
        out['ks16_crc_supported'] = {str(k): v for k, v in S.crc16.items()}
        out['claimed_mask'] = [bytes(S.M[r]).hex() for r in range(4)]
        rec = S.rec
        # stream flags over the whole target
        out['stream_flags'] = dict(bfi_out=int((rec['bfi_out'] != 0).sum()), ber_detect=int((rec['ber_detect'] != 0).sum()),
                                   clip_frames=int((rec['clip_count'] != 0).sum()),
                                   spt_shortened_frames=int((rec['spt_shortened'] != 0).sum()))
        # frame table for cycles 6..14
        table = []
        for c in HQ_CYC:
            for r in range(4):
                f = 4*c + r
                x = rec[f]
                table.append(dict(cyc=c, role=r, f=f, mode='%02x' % S.plain[f, 0], kind=int(x['kind']),
                                  clas=CLAS.get(int(x['hqswb_clas']), str(int(x['hqswb_clas']))),
                                  transient=int(x['is_transient']), bands=int(x['bands']), nz=int(x['nz']),
                                  sum_abs=int(np.abs(S.P[f]).sum()), env_end=int(x['bit_env_end']),
                                  tcq_start=int(x['bit_tcq_start']), tcq_block_end=int(x['bit_tcq_block_end']),
                                  ar_end=int(x['bit_ar_end']), hq_end=int(x['bit_hq_end']),
                                  spt_shortened=int(x['spt_shortened'])))
        out['frames_cyc6_14'] = table
        n0 = S.rec_next0
        out['next_group_frame0'] = dict(mode='%02x' % S.nxt[0, 0], kind=int(n0['kind']), clas=int(n0['hqswb_clas']),
                                        transient=int(n0['is_transient']), nz=int(n0['nz']))
        out['transient_frames'] = [t for t in table if t['transient']]
        # LIGHT with the stream context reproduces STREAM pulses for every HQ frame (sanity)
        eq = []
        for r in range(4):
            idx = S.hq_frames(r)
            P, ok, _ = decode_role(pp, S, idx, S.plain[idx][None], stop=True)
            eq.append(bool(np.array_equal(P[0], S.P[idx])))
        out['light_ctx_equals_stream'] = eq
        # statistics
        stats = {}
        for r, name in ((1, 'R0->R1'), (2, 'R1->R2'), (3, 'R2->R3')):
            pr = S.pairs('prev', r)
            v = [float(mdct_cos(S.ref_pulses(a), S.ref_pulses(b))) for a, b in pr]
            mad = [float(np.nanmean(np.abs(S.E[a, :22] - S.E[b, :22]))) for a, b in pr]
            stats[name] = dict(pairs=pr, cycles=[a // 4 for a, _ in pr], per_pair=[round(x, 4) for x in v],
                               mean=round(float(np.mean(v)), 4), handoff=HANDOFF[name], env_mad=round(float(np.mean(mad)), 4))
        a, b = 59, 60
        v = float(mdct_cos(S.ref_pulses(a), S.ref_pulses(b)))
        from common import band_energies
        En = band_energies(S.rec_next0[None])[0]
        stats['R3[c14]->n0'] = dict(value=round(v, 4), handoff=HANDOFF['R3[c14]->n0'],
                                    env_mad=round(float(np.nanmean(np.abs(S.E[59, :22] - En[:22]))), 4))
        # all-frames (incl. transient) means for reference
        for r, name in ((1, 'R0->R1'), (2, 'R1->R2'), (3, 'R2->R3')):
            v = [float(mdct_cos(S.P[4*c + r - 1], S.P[4*c + r])) for c in HQ_CYC]
            stats[name]['mean_incl_transient'] = round(float(np.mean(v)), 4)
        out['stats'] = stats
        print(np.array([[t['transient'] for t in table if t['role'] == r] for r in range(4)]))
        for k, s in stats.items():
            print(k, s.get('mean', s.get('value')), 'handoff', s['handoff'], 'MAD', s['env_mad'])
        print('flags', out['stream_flags'], 'light==stream', eq)
    dump_json('step12.json', out)


if __name__ == '__main__':
    main()
