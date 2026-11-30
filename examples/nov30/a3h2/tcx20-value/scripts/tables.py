"""Print the README's markdown tables straight from the JSON receipts (no numbers typed by hand).

    python3 work/a3h2/tcx20-value/scripts/tables.py
"""
import json

from common import RESULTS, EVAL, TUNING

M = json.loads((RESULTS / 'main_eval.json').read_text())
T = json.loads((RESULTS / 'main_tuning.json').read_text())
P = json.loads((RESULTS / 'plan_eval.json').read_text())['sources']
PT = json.loads((RESULTS / 'plan_tuning.json').read_text())['sources']
J = json.loads((RESULTS / 'j10_broadcast.json').read_text()) if (RESULTS / 'j10_broadcast.json').exists() else None
B = json.loads((RESULTS / 'broadcast_prep.json').read_text())
SRC = [n for _, n in EVAL]
TN = TUNING[0][1]
SHORT = {'librosa-brahms': 'brahms', 'librosa-fishin': 'fishin', 'librosa-vibeace': 'vibeace', 'nov27-programme': 'nov27',
         'wangjaesan-02-seashore': 'seashore', 'wjs-04-merry-laughter': 'wjs04', 'wjs-07-wellside': 'wjs07',
         'wjs-10-return-voyage': 'wjs10', 'wjs-13-cuckoos': 'wjs13', 'wjs-01-happy-country': 'wjs01 (TUNING)'}


def f(x, nd=1):
    if x is None:
        return '–'
    if isinstance(x, str):
        return x
    return f'{x:.{nd}f}'


def cell(e, m='lsd_lo'):
    return f"{f(e['eq'][m])} [{f(e['ci95'][m][0])}, {f(e['ci95'][m][1])}]"


def dcell(d, m='lsd_lo'):
    d = d[m]
    return f"{f(d['point'])} [{f(d['ci'][0]) if d['ci'] else '–'}, {f(d['ci'][1]) if d['ci'] else '–'}]"


def hdr(cols):
    print('| ' + ' | '.join(cols) + ' |')
    print('|' + '---|' * len(cols))


print('\n### shares')
hdr(['', *[SHORT[s] for s in SRC], SHORT[TN]])
rows = [('hidden-role frames', lambda p: str(p['hidden_frames'])),
        ('TCX20 share of hidden-role frames', lambda p: f"{100 * p['hidden_tcx_share']:.1f}%"),
        ('HQ share of hidden-role frames', lambda p: f"{100 * p['hidden_hq_share']:.1f}%"),
        ('TCX-eligible role-groups (K5)', lambda p: f"{sum(p['tcx_eligible_role_groups'].values())} / {p['hidden_role_groups']}"),
        ('TCX20 frames in eligible roles', lambda p: f"{p['tcx_frames_in_tcx_eligible_roles']} / {p['hidden_tcx']}"),
        ('escape LSBs reach j10 (TCX20 frames, all roles)', lambda p: f"{100 * p['lsb_reaches_j10_share_all_roles']:.1f}%"),
        ('j10 gate value changes abs(x) (roles 0-2, mean of 5 draws)',
         lambda p: f"{100 * sum(p['j10gate_changes_absx_share_roles012']) / 5:.1f}%"),
        ('j9 pinned by the gate (role-groups, roles 1-3)',
         lambda p: f"{sum(p['gate_class'][f'j9_role{r}']['pinned'] for r in (1, 2, 3))} / {sum(p['gate_class'][f'j9_role{r}']['role_groups'] for r in (1, 2, 3))}"),
        ('j10 pinned by the gate (roles 1-2)',
         lambda p: f"{sum(p['gate_class'][f'j10_role{r}']['pinned'] for r in (1, 2))} / {sum(p['gate_class'][f'j10_role{r}']['role_groups'] for r in (1, 2))}")]
for nm, fn in rows:
    print(f'| {nm} | ' + ' | '.join(fn(P[s]) for s in SRC) + f' | {fn(PT[TN])} |')

KEY = ['conceal', 'tcx_exact_conceal', 'tcx_j10gate', 'tcx_j10rand', 'tcx_j9j10gate', 'tcx_j9j10rand', 'tcx_k5_conceal',
       'r1_tcx_exact_conceal', 'r1_tcx_j10gate', 'r1_tcx_j9j10gate', 'r1_tcx_k5_conceal', 'hq_exact_conceal',
       'tcx_hq_exact_conceal', 'tcx_role_k5', 'tcx_role_k5_j10gate', 'tcx_role_k5_j10rand', 'tcx_role_k5_j9j10gate',
       'r1_tcx_role_k5', 'r1_tcx_role_k5_j10gate', 'r1_tcx_role_k5_j9j10gate', 'tcxhq_role_k5', 'clean_tcx_j10gate', 'all_exact']
for m, title in (('lsd_lo', 'eq erasure LSD<8k'), ('esr_db', 'eq erasure ESR')):
    print(f'\n### {title}: point [95% CI]')
    hdr(['condition', *[SHORT[s] for s in SRC], 'median', SHORT[TN]])
    for c in KEY:
        med = M['pooled_conditions'][c][m]['median']
        print(f'| `{c}` | ' + ' | '.join(cell(M['per_source'][s]['conditions'][c], m) for s in SRC) +
              f" | {f(med)} | {cell(T['per_source'][TN]['conditions'][c], m)} |")

DK = ['gain_tcx_exact_conceal', 'gain_tcx_k5_conceal', 'gain_r1_tcx_exact_conceal', 'gain_r1_tcx_k5_conceal',
      'gain_hq_exact_conceal', 'gain_tcx_hq_exact_conceal', 'gain_tcx_role_k5', 'gain_r1_tcx_role_k5', 'gain_tcxhq_role_k5',
      'gain_tcx_j10gate', 'gain_tcx_j9j10gate', 'gain_tcx_role_k5_j10gate', 'gain_r1_tcx_role_k5_j10gate',
      'cost_tcx_j10gate', 'cost_tcx_j10rand', 'cost_tcx_j9j10gate', 'cost_tcx_j9j10rand', 'cost_r1_tcx_j10gate',
      'cost_r1_tcx_j9j10gate', 'cost_tcx_role_k5_j10gate', 'cost_tcx_role_k5_j10rand', 'cost_tcx_role_k5_j9j10gate',
      'cost_r1_tcx_role_k5_j10gate', 'cost_r1_tcx_role_k5_j9j10gate', 'cost_clean_tcx_j10gate',
      'whole_role_bonus_tcx_k5', 'whole_role_bonus_r1_k5', 'hq_on_top_of_tcx', 'eligibility_loss_tcx']
print('\n### differences LSD<8k: point [95% CI]; columns: median, mean [hier CI], CI>0 / CI<0 counts')
hdr(['difference', *[SHORT[s] for s in SRC], 'median', 'mean [hier. CI]', 'CI>0', 'CI<0', SHORT[TN]])
for dn in DK:
    pl = M['pooled_differences'][dn]['lsd_lo']
    hc = pl['mean_hier_ci95']['ci']
    print(f'| `{dn}` | ' + ' | '.join(dcell(M['per_source'][s]['differences'][dn]) for s in SRC) +
          f" | {f(pl['median'])} | {f(pl['mean'])} [{f(hc[0]) if hc else '–'}, {f(hc[1]) if hc else '–'}] | {pl['ci_above_zero']} | {pl['ci_below_zero']} | {dcell(T['per_source'][TN]['differences'][dn])} |")

print('\n### cost share of the gain (LSD<8k): point [95% CI]')
hdr(['fill', *[SHORT[s] for s in SRC], 'median', SHORT[TN]])
for fl, med in M['cost_share_median'].items():
    def cs(x):
        e = x['cost_share'][fl]['lsd_lo']
        if e['point'] is None:
            return '–'
        c = e.get('ci')
        return f"{100 * e['point']:.0f}% [{100 * c[0]:.0f}, {100 * c[1]:.0f}]" if c else f"{100 * e['point']:.0f}%"
    print(f'| `{fl}` | ' + ' | '.join(cs(M['per_source'][s]) for s in SRC) +
          f" | {f(100 * med['lsd_lo'], 0) if med['lsd_lo'] is not None else '–'}% | {cs(T['per_source'][TN])} |")

print('\n### decisions')
for k, v in M['decisions'].items():
    if k.startswith(('D1', 'D2')):
        print(k, v)
print('D3 conditions reaching 25%:', {c: {SHORT[s]: (v['reaches_on'], v['robust_on'], v['eq_lsd_lo'], v['ci_lsd_lo'], v['eq_esr'], v['ci_esr'])
                                       for s, v in d.items()} for c, d in M['decisions']['D3_25pct_line'].items()})
print('D5', M['decisions']['D5_additivity'])
print('controls', M['controls'], T['controls'])
print('A1 context', M['a1_context_eq_lsd_lo'])

if J is None:
    raise SystemExit
print('\n### Q4 EQ-T (% of role-0 TCX20 frames concealed-equivalent), LSD<8k: point [CI]; ESR in second table')
for m in ('lsd_lo', 'esr_db'):
    hdr(['stream', 'split', 'role-0 TCX20 frames', 'LSBs reach j10', 'j10 changes abs(x)', 'J10g', 'J10r', 'J10g_all', 'J9g', 'J9r'])
    for sid, r in J['streams'].items():
        nfr = B['captures'][sid]['role0_tcx20'] if sid in B['captures'] else None
        def a(arm):
            e = r[arm]
            return f"{f(e['eq_t'][m])} [{f(e['ci'][m][0])}, {f(e['ci'][m][1])}]"
        print(f"| {SHORT.get(sid, sid)} | {r['split']} | {nfr if nfr else '–'} | {100 * r['lsb_share']:.1f}% | {100 * r['absx_change_share']:.1f}% | "
              + ' | '.join(a(x) for x in ('J10g', 'J10r', 'J10g_all', 'J9g', 'J9r')) + ' |')
    print()
print('\n### Q4 per-frame strata (J10g): mean damage dB over frame + 3 windows; ratio to conceal (C_100)')
hdr(['stream', 'abs(x) changed: frames / dB / ratio', 'abs(x) unchanged', 'all'])
for sid, r in J['streams'].items():
    s = r['strata']
    def g(k):
        return f"{f(s[k]['frames'], 0)} / {f(s[k]['damage_db'], 2)} / {f(s[k]['ratio_to_conceal'], 3)}"
    print(f"| {SHORT.get(sid, sid)} | {g('absx_changed')} | {g('absx_unchanged')} | {g('all')} |")
print('\nQ4 decisions', json.dumps(J['decisions'], indent=0))
print('part b', json.dumps(J['part_b'], indent=0)[:4000])
