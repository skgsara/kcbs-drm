"""Review check v3: job P with line C's f_C, l_C (critic M3). Runs power.py's own power() with --calib, writing
into work/v4-k256-prep/synth/power-calib/ (the power role's files are left as they are), then sizes (v) and the joint
NI pass probability with C5d's measured per-block SD. Light: no decoder, about 15-30 s CPU."""
import importlib.util, json, math, shutil
from pathlib import Path
from scipy.stats import norm
ROOT = Path('.').resolve()
spec = importlib.util.spec_from_file_location('power_mod', ROOT/'examples/dec04/v4-k256-prep/power/power.py')
P = importlib.util.module_from_spec(spec); spec.loader.exec_module(P)
OUT = ROOT/'work/v4-k256-prep/synth/power-calib'; OUT.mkdir(parents=True, exist_ok=True)
for f in ('discord.json', 'estoi.json'):
    shutil.copy(ROOT/'work/v4-k256-prep/power'/f, OUT/f)
P.OUT = OUT
CAL = 'work/v4-k256-prep/role3-calib/calib/report.json'
o = P.power(CAL)
rep = json.loads(Path(CAL).read_text())
fC, lC = rep['power_inputs']['f_C'], rep['power_inputs']['l_C']
pf, pl = min(P.PF_CAP, fC/P.CAL_ROLES), max(P.PL_FLOOR, lC/P.CAL_ROLES)
z = norm.ppf(1 - P.ALPHA); z80 = norm.ppf(0.8)
E5 = rep['estoi_descriptive_t0p7']
sd_c5d = E5['pooled']['per_block_diff_sd']
ex = dict(f_C=fC, l_C=lC, p_f=pf, p_l=pl, N80=o['design']['N80_mcnemar'], framing=o['framing'],
          power_by_sets={N: round(P.power_mcnemar(N*P.N_SET, pf, pl)[0], 4) for N in range(1, 9)},
          sd_c5d_pooled=sd_c5d)
v = {}
for lab, sd in (('c5d_pooled', sd_c5d), ('c5d_vb05', E5['vb05']['per_block_diff_sd']),
                ('k64_pooled', 0.00623)):
    blocks = ((z + z80)*sd/P.PRIZE)**2
    v[lab] = dict(sd=sd, blocks=round(blocks, 1), sets=math.ceil(math.ceil(blocks)/P.BLOCKS_SET),
                  power={N: round(float(norm.cdf(P.PRIZE*math.sqrt(N*P.BLOCKS_SET)/sd - z)), 4) for N in (1, 2, 3, 4, 7)})
ex['v_sizing'] = v
D = json.loads((OUT/'discord.json').read_text())
ca = D['syn_250groups_role3_correct_among_accepted_0p7']['refitK64_256_vs_v3_32']
jt = {}
for N in (1, 2, 3, 4, 7):
    p_i = P.power_boot(N*P.N_SET, pf, pl, P.NI_MARGIN)
    p_ii = float(norm.cdf(((pf - pl) - P.NI_MARGIN)/(ca['sd']*math.sqrt(ca['n_roles']/(N*P.N_SET))) - z))
    p_v = float(norm.cdf(P.PRIZE*math.sqrt(N*P.BLOCKS_SET)/sd_c5d - z))
    jt[N] = dict(i=round(p_i, 4), ii=round(p_ii, 4), v=round(p_v, 4), joint_if_independent=round(p_i*p_ii*p_v, 4))
ex['ni_joint_helps_as_designed_c5d_sd'] = jt
ex['ni_i_design'] = o['noninferiority_i_top1']['scenarios']['design']
print(json.dumps(ex, indent=1, default=str))
json.dump(ex, open(OUT/'extra.json', 'w'), indent=1, default=str)
