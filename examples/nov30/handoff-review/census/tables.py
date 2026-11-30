"""Render the markdown tables used in README.md from census.json and decoder_check.json."""
import json, os, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
r = json.load(open(os.path.join(HERE, 'census.json')))
d = json.load(open(os.path.join(HERE, 'decoder_check.json')))
P = lambda x: '—' if x is None else ('%.1f' % x)
out = []
out.append('### Sessions (deduplicated by counter)\n')
out.append('| Session (est. start) | Source | Complete groups | Counter span (groups) | Full ks[0..15] | HQ / TCX20 / ACELP+GSC frames % | GSC+HQ K=3 / 5 / 8 | HQ-only K=3 / 5 / 8 | Partial K=5 | HQ-only K=5, % of span |')
out.append('|---|---|---:|---:|---:|---|---|---|---:|---:|')
for s in r['sessions']:
    a = s['a1_family_pct']
    src = s['category']
    if src == 'nov_dream':
        src = ', '.join(sorted({f.split('/')[-1].replace('.bin', '') for f in s['files']}))
    elif src == 'march':
        src = 'March dumps (%d files)' % len(s['files'])
    else:
        src = 'examples (%d files)' % len(s['files'])
    g = '/'.join('%d' % s[K]['gsc_hq']['groups'] for K in ('K3', 'K5', 'K8'))
    h = '/'.join('%d' % s[K]['hq_only']['groups'] for K in ('K3', 'K5', 'K8'))
    out.append('| %s (%s UTC) | %s | %d | %d | %d | %s / %s / %s | %s | %s | %d | %s |' % (
        s['est_kst_first'], s['est_utc_first'][11:], src, s['complete_groups'], s['span_groups'], s['full_ks_groups'],
        P(a['HQ']), P(a['TCX20']), P(a['ACELP_incl_GSC']), g, h, s['K5']['partial']['groups'], P(s['K5']['hq_only']['pct_span'])))
out.append('\n### Tiers, pooled and by source category\n')
out.append('| Set | Complete groups | Tier | K=3 | K=5 | K=8 |')
out.append('|---|---:|---|---|---|---|')
sets = [('All sources (pooled)', r['pooled'])] + [(k, v) for k, v in r['by_category'].items()]
for name, v in sets:
    for tier, label in (('gsc_hq', 'GSC+HQ'), ('hq_only', 'HQ-only (Track A)'), ('partial', 'Partial (≥1 of roles 1-3)')):
        cells = ['%d (%s%% of groups; %s%% of span)' % (v[K][tier]['groups'], P(v[K][tier]['pct_complete']), P(v[K][tier]['pct_span'])) for K in ('K3', 'K5', 'K8')]
        out.append('| %s | %d | %s | %s |' % (name, v['complete_groups'], label, ' | '.join(cells)))
v = r['pooled']
out.append('| Full ks[0..15] only (Nov 25-26 contrib) | %d | GSC+HQ | %s |' % (v['full_ks_groups'], ' | '.join('%d (%s%%)' % (v[K]['full_ks']['gsc_hq']['groups'], P(v[K]['full_ks']['gsc_hq']['pct_full_ks'])) for K in ('K3', 'K5', 'K8'))))
out.append('| Full ks[0..15] only | %d | HQ-only | %s |' % (v['full_ks_groups'], ' | '.join('%d (%s%%)' % (v[K]['full_ks']['hq_only']['groups'], P(v[K]['full_ks']['hq_only']['pct_full_ks'])) for K in ('K3', 'K5', 'K8'))))
out.append('| Full ks[0..15] only | %d | Partial | %s |' % (v['full_ks_groups'], ' | '.join('%d (%s%%)' % (v[K]['full_ks']['partial']['groups'], P(v[K]['full_ks']['partial']['pct_full_ks'])) for K in ('K3', 'K5', 'K8'))))
out.append('| Full ks[0..15] only | %d | GSC+HQ, role 1 counted by stationary (non-transient) 0xF8 | %s |' % (v['full_ks_groups'], ' | '.join('%d' % v[K]['full_ks']['gsc_hq_role1_stationary']['groups'] for K in ('K3', 'K5', 'K8'))))
out.append('| Full ks[0..15] only | %d | GSC+HQ and next group also full-keyed | %s |' % (v['full_ks_groups'], ' | '.join('%d' % v[K]['gsc_hq_with_next_group_keyed'] for K in ('K3', 'K5', 'K8'))))
out.append('\n### Sensitivity variants (pooled)\n')
out.append('| Variant | K=3 | K=5 | K=8 |')
out.append('|---|---:|---:|---:|')
out.append('| GSC+HQ, GSC = any SWB GSC index (INACTIVE 0x70-0x77 or AUDIO 0x68-0x6F) | %s |' % ' | '.join(str(v[K]['gsc_hq_anyGSC']['groups']) for K in ('K3', 'K5', 'K8')))
out.append('| HQ-only with the longest consecutive 0xF8 run ≥ K (instead of count) | %s |' % ' | '.join(str(v[K]['hq_only_run']['groups']) for K in ('K3', 'K5', 'K8')))
out.append('| HQ-only and role 0 also ≥ K 0xF8 (the R0→R1→R2→R3 reference chain) | %s |' % ' | '.join(str(v[K]['chain_hq']['groups']) for K in ('K3', 'K5', 'K8')))
out.append('| Roles 1-3 eligible: 0 / 1 / 2 / 3 roles (HQ-only rule) | %s |' % ' | '.join(' / '.join(map(str, v[K]['roles_eligible_hist_hq'])) for K in ('K3', 'K5', 'K8')))
out.append('| Roles 1-3 eligible: 0 / 1 / 2 / 3 roles (GSC+HQ rule) | %s |' % ' | '.join(' / '.join(map(str, v[K]['roles_eligible_hist_gsc'])) for K in ('K3', 'K5', 'K8')))
out.append('| Share of the 27 hidden bytes in eligible roles, HQ-only rule | %s |' % ' | '.join(P(v[K]['hidden_bytes_reachable_pct_hq']) + '%' for K in ('K3', 'K5', 'K8')))
out.append('| Share of the 27 hidden bytes in eligible roles, GSC+HQ rule | %s |' % ' | '.join(P(v[K]['hidden_bytes_reachable_pct_gsc']) + '%' for K in ('K3', 'K5', 'K8')))
out.append('\n### Mode bytes, pooled (%d frames)\n' % sum(x['frames'] for x in r['mode_hist']))
out.append('| Family | Mode bytes | Frames % |')
out.append('|---|---|---:|')
fam = r['pooled']['frame_family_pct']
for k, bytes_ in (('HQ_F8', 'F8'), ('HQ_F9', 'F9'), ('HQ_FA', 'FA'), ('HQ_FB', 'FB'), ('TCX20', 'FC-FF'), ('GSC_INA_BWE', '74-77'),
                  ('GSC_INA_TBE', '70-73'), ('GSC_AUD', '68-6F'), ('ACELP_SWB', '50-67, 98-A7'), ('ACELP_other', 'other < E8'), ('LRMDCT_NB_WB', 'E8-F7')):
    out.append('| %s | %s | %s |' % (k, bytes_, P(fam[k])))
out.append('\nTop mode bytes: ' + ', '.join('%s %s%%' % (x['mode'], P(x['pct'])) for x in r['mode_hist'][:16]))
out.append('\n### Decoder cross-check (role-0 frames of %d full-keyed groups, %d frames)\n' % (d['groups'], d['frames']))
out.append('| Mode family | Decoder core | coder_type | bwidth | hq_core_type | Frames |')
out.append('|---|---|---|---:|---|---:|')
for x in d['family_vs_decoder']:
    out.append('| %s | %s | %s | %s | %s | %d |' % (x['family'], x['core'], x['coder_type'], x['bwidth'], x['hq_core_type'], x['frames']))
out.append('\n### Inputs contributing at least one complete group\n')
out.append('| File | Category | Complete groups | Counters | SHA-256 |')
out.append('|---|---|---:|---|---|')
for f in r['files']:
    if f['complete_groups']:
        out.append('| `%s` | %s | %d | %d–%d | `%s` |' % (f['path'], f['category'], f['complete_groups'], f['counter_first'], f['counter_last'], f['sha256']))
z = [f['path'] for f in r['files'] if not f['complete_groups']]
out.append('\nScanned with no complete group (%d): %s' % (len(z), ', '.join('`%s`' % p for p in z)))
open(os.path.join(HERE, 'tables.md'), 'w').write('\n'.join(out) + '\n')
print('\n'.join(out))

# compact JSON summary of the headline numbers
p = r['pooled']
summary = dict(
    study='census', unique_complete_groups=r['unique_complete_groups'], files_scanned=len(r['files']),
    files_contributing=sum(f['complete_groups'] > 0 for f in r['files']), duplicate_copy_disagreements=len(r['disagreeing_counters']),
    recorded_span_groups=p['span_groups'], full_ks_groups=p['full_ks_groups'],
    frame_family_pct=p['frame_family_pct'], a1_family_pct=p['a1_family_pct'],
    tiers={K: {t: p[K][t] for t in ('gsc_hq', 'hq_only', 'partial', 'chain_hq')} for K in ('K3', 'K5', 'K8')},
    tiers_full_ks={K: p[K]['full_ks'] for K in ('K3', 'K5', 'K8')},
    gsc_hq_with_next_group_keyed={K: p[K]['gsc_hq_with_next_group_keyed'] for K in ('K3', 'K5', 'K8')},
    hidden_bytes_reachable_pct={K: dict(hq_only=p[K]['hidden_bytes_reachable_pct_hq'], gsc_hq=p[K]['hidden_bytes_reachable_pct_gsc']) for K in ('K3', 'K5', 'K8')},
    by_category={c: {K: dict(gsc_hq=v[K]['gsc_hq'], hq_only=v[K]['hq_only']) for K in ('K3', 'K5', 'K8')} | dict(complete_groups=v['complete_groups'])
                 for c, v in r['by_category'].items()},
    transient_F8_role01_full_ks=r['transient_F8_role01_full_ks'],
    segments={K: {k: v for k, v in r['segments'][K].items() if k != 'list'} for K in ('K3', 'K5', 'K8')},
    runs_K5={t: dict(strict=r['clustering']['K5_' + t]['strict_runs'], bridged=r['clustering']['K5_' + t]['bridged_runs'],
                     clusters_gap30s=r['clustering']['K5_' + t]['clusters_gap30s']['n'],
                     clusters_gap120s=r['clustering']['K5_' + t]['clusters_gap120s']['n']) for t in ('gsc_hq', 'hq_only')},
    target_43752489=dict(nF8=r['target']['features']['nF8'], nGSC=r['target']['features']['nGSC'],
                         gsc_hq_by_K={k: v['gsc_hq'] for k, v in r['target']['tiers'].items()},
                         transient_F8_cycles_under_claimed_key=r['target']['transient_F8_cycles_under_claimed_key']),
    decoder_check=dict(groups=d['groups'], frames=d['frames']))
json.dump(summary, open(os.path.join(HERE, 'summary.json'), 'w'), indent=1)
