#!/usr/bin/env python3
"""Regression of the scheduled receiver against the existing listeners (development data only).

    work/venv311/bin/python examples/dec04/scheduler/regress.py NAME KEYED HIDDEN OUTROOT [--estoi-am AM.wav]

KEYED is a keyed_listen.py output; HIDDEN a hidden_listen_v2.py output on it with the frozen v3 model
and its default policies (so its report.json holds the solver_p_g and solver_all_p_g hashes). Runs
scripts/scheduled_listen.py with --gate none, v1, v3 and all (solvers reused via --hidden), then checks:
  none == keyed_listen.py      keyed.192 stream hash and PCM hash
  v3   == hidden_listen_v2.py  solver_p_g.192 stream hash and PCM hash
  all  == hidden_listen_v2.py  solver_all_p_g.192 (extra check of the same assembly)
and writes OUTROOT/NAME/regress.json with the frame-treatment counts of every gate.
It fails unless HIDDEN's report names the frozen v3 re-ranker model (SHA-256 33327126...). An existing
OUTROOT/NAME/gate-*/report.json is reused only if it was made on the same keyed stream and solver
directory, names the same model, and its stream file still hashes to the stated value; --force reruns.
With --estoi-am (November 28 only: the 6100 kHz AM reference, SHA-256 c9215072...), each WAV is also
scored with examples/dec02/keyed-speech/score_am.py. Those numbers are descriptive: November 28 is spent,
and they decide nothing.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scheduler import V3_MODEL_SHA256, main as scheduled, sha256  # noqa: E402

GATES = ('none', 'v1', 'v3', 'all')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('name')
    ap.add_argument('keyed')
    ap.add_argument('hidden')
    ap.add_argument('outroot')
    ap.add_argument('--estoi-am')
    ap.add_argument('--force', action='store_true', help='rerun every gate even if a report exists')
    a = ap.parse_args()
    out = Path(a.outroot)/a.name
    out.mkdir(parents=True, exist_ok=True)
    krep = json.loads((Path(a.keyed)/'report.json').read_text())
    hrep = json.loads((Path(a.hidden)/'report.json').read_text())
    if hrep.get('model_sha256') != V3_MODEL_SHA256:
        raise SystemExit(f"{a.hidden} names re-ranker model {hrep.get('model_sha256')}, not the frozen v3 model")
    res = dict(name=a.name, keyed=a.keyed, hidden=a.hidden, hidden_model_sha256=hrep.get('model_sha256'),
               keyed_report=dict(slots=krep['slots'], erased_slots=krep['erased_slots'], keys=krep['keys']),
               hidden_report={k: hrep[k] for k in ('live_groups', 'lsf_roles_solved', 'lsf_roles_accepted',
                                                   'lsf_roles_v1_rule', 'pitch_roles', 'gain_roles')},
               gates={}, checks={})
    for g in GATES:
        d = out/f'gate-{g}'
        r = None
        if (d/'report.json').exists() and not a.force:
            r = json.loads((d/'report.json').read_text())
            same = (r.get('keyed_stream_sha256') == krep['stream_sha256']
                    and (g == 'none' or (r.get('solvers') and Path(r['solvers']).resolve() == Path(a.hidden).resolve()
                                         and r.get('model_sha256') == V3_MODEL_SHA256))
                    and (d/'scheduled.192').exists() and sha256(d/'scheduled.192') == r['stream_sha256'])
            if not same:
                raise SystemExit(f'{d}/report.json does not match the current inputs; rerun with --force')
        if r is None:
            if (d/'report.json').exists():
                import shutil
                shutil.rmtree(d)
            argv = [str(d), '--keyed', a.keyed, '--gate', g]
            if g != 'none':
                argv += ['--hidden', a.hidden]
            r = scheduled(argv)
        res['gates'][g] = dict(model_sha256=r.get('model_sha256'), stream_sha256=r['stream_sha256'], pcm_sha256=r['pcm_sha256'],
                               kept_slots=r['kept_slots'], treatments=r['summary']['treatments'],
                               reasons=r['summary']['reasons'], by_role_class=r['summary']['by_role_class'])
    G, P = res['gates'], hrep['policies']
    res['checks'] = {
        'none_vs_keyed_listen': dict(stream=G['none']['stream_sha256'] == krep['stream_sha256'],
                                     pcm=G['none']['pcm_sha256'] == krep['pcm_sha256']),
        'v3_vs_hidden_listen_v2_solver_p_g': dict(stream=G['v3']['stream_sha256'] == P['solver_p_g']['stream_sha256'],
                                                  pcm=G['v3']['pcm_sha256'] == P['solver_p_g']['pcm_sha256'],
                                                  kept=G['v3']['kept_slots'] == P['solver_p_g']['kept_slots']),
        'all_vs_hidden_listen_v2_solver_all_p_g': dict(stream=G['all']['stream_sha256'] == P['solver_all_p_g']['stream_sha256'],
                                                       pcm=G['all']['pcm_sha256'] == P['solver_all_p_g']['pcm_sha256']),
    }
    if a.estoi_am:
        args = [f'{g}={out}/gate-{g}/scheduled.wav' for g in GATES]
        subprocess.run([sys.executable, str(ROOT/'examples/dec02/keyed-speech/score_am.py'), a.estoi_am,
                        str(out/'estoi-descriptive.json')] + args, check=True)
        sc = json.loads((out/'estoi-descriptive.json').read_text())
        res['estoi_descriptive'] = {g: dict(primary=sc[g]['secondary_selected_lag']['primary'],
                                            lag_ms=sc[g]['secondary_selected_lag']['lag_ms'],
                                            shift_control=sc[g]['five_second_shift_control']) for g in GATES}
        res['estoi_note'] = ('November 28 is spent: descriptive only, decides nothing, no claim. '
                             'score_am.py panels and lag rule as in the dec02/dec03 runs.')
    (out/'regress.json').write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(dict(name=a.name, checks=res['checks'],
                          treatments={g: G[g]['treatments'] for g in GATES}), indent=1))
    failed = [k for k, v in res['checks'].items() if not all(v.values())]
    if failed:
        raise SystemExit(f'bit-exact check failed: {", ".join(failed)}')


if __name__ == '__main__':
    main()
