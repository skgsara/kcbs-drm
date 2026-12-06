"""Per-frame scheduled receiver: one G.192 stream from a keyed_listen.py output (development, integration).

Library half of scripts/scheduled_listen.py. It reuses, unmodified:
  scripts/keyed_listen.py                 load_transport, keyed_timeline, words, decode, is_acelp
  examples/dec03/live/hidden_listen.py    live_groups (the solvers' view of the keyed, complete groups)
  examples/dec03/live-v2/hidden_listen_v2.py   run as a subprocess to produce the solver outputs
                                          (joint.npz, pitch.npy, gain.npy) with the frozen v3 model
  examples/dec03/syn/syn_listen.py        stream(): the solved-role and gain words
  examples/dec03/v4-k64/null_summary.py   v1_rule(): the v1 accept rule on the v1 pick
and decides per slot with frame_policy.decide().
"""
import csv
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
D3 = ROOT/'examples/dec03'
HERE = Path(__file__).resolve().parent
for p in (ROOT/'scripts', D3/'syn', D3/'live', D3/'v4-k64', HERE):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
from group_key_audit import write_g192  # noqa: E402
from keyed_listen import decode, keyed_timeline, load_transport, words  # noqa: E402
from frame_policy import (CONCEAL, EXACT, FILL, SOLVED, TREATMENTS, Config, Evidence, decide,  # noqa: E402
                          mode_class)

V3_MODEL = ROOT/'work/dec03-rerank/model-v3-signed-nostatic.pkl'
V3_MODEL_SHA256 = '33327126991e8ffa0da81bc3a7094f2444cdd1007d14461b236b11de6e467c6f'   # live-v3/protocol.md
V3_THRESHOLD = 0.7          # hidden_listen_v2.THRESHOLD (frozen in live-v3/protocol.md)
DECODER = ROOT/'work/evs_gcc_independent/EVS_dec'
HIDDEN_LISTENER = D3/'live-v2/hidden_listen_v2.py'


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_keyed(keyed):
    """The keyed_listen.py output: report, transport arrays, keys and the rebuilt keyed timeline.
    The rebuilt stream must hash to the report's stream_sha256 (as hidden_listen_v2.py checks)."""
    keyed = Path(keyed)
    rep = json.loads((keyed/'report.json').read_text())
    transport = Path(rep['transport'])
    if not transport.is_absolute():
        transport = ROOT/transport
    counters, du, present = load_transport(transport)
    with np.load(keyed/'keys.npz') as z:
        ks16, accepted = z['ks'], z['accepted']
    first, frames0, keep0, kind = keyed_timeline(counters, du, present, ks16, accepted, 'fill')
    return dict(rep=rep, counters=counters, du=du, present=present, ks16=ks16, accepted=accepted,
                first=first, frames0=frames0, keep0=keep0, kind=kind)


def run_hidden(keyed, out, model, python):
    """Run the frozen hidden-role listener (v2 code, v3 model) for its solver outputs; decode one policy."""
    cmd = [sys.executable, str(HIDDEN_LISTENER), str(Path(keyed).resolve()), str(Path(out).resolve()),
           '--model', str(model), '--python', python, '--policies', 'base']
    with open(Path(out).parent/'hidden.log', 'w') as fh:
        subprocess.run(cmd, check=True, stdout=fh, stderr=subprocess.STDOUT)


def load_solvers(hidden, keyed_sha, model, gate, n_live):
    """Solver outputs of a hidden_listen_v2.py run on the same keyed stream with the given model.

    Refuses: a directory without report.json; a report on another keyed stream; a report naming another
    re-ranker model; for gates v3 and all, a report that names no model (the v1 listener's report has
    none, and its joint.npz has no confidences); a (gid, role) record at or past the live-group count;
    --gate v3 when every confidence is NaN (lsf_joint.py ran without --rerank).
    Returns lsf, pitch, gain and the model hash the report names (or None)."""
    hidden = Path(hidden)
    rep_path = hidden/'report.json'
    if not rep_path.exists():
        raise SystemExit(f'{hidden} has no report.json: not a hidden_listen_v2.py output')
    hrep = json.loads(rep_path.read_text())
    if hrep.get('keyed_stream_sha256') != keyed_sha:
        raise SystemExit(f'{hidden} was run on a different keyed stream')
    model_sha = hrep.get('model_sha256')
    if model_sha is None and gate in ('v3', 'all'):
        raise SystemExit(f'{hidden}/report.json names no re-ranker model; gate {gate} needs a re-ranked run')
    if model_sha is not None and model_sha != sha256(model):
        raise SystemExit(f'{hidden} was run with re-ranker model {model_sha[:12]}..., not {model}')
    from null_summary import v1_rule
    J = dict(np.load(hidden/'joint.npz'))
    if len(J['gid']) and int(J['gid'].max()) >= n_live:
        raise SystemExit(f'{hidden}/joint.npz has group ids past the {n_live} live groups of this keyed output')
    if gate == 'v3' and len(J['conf']) and np.isnan(J['conf']).all():
        raise SystemExit(f'{hidden}/joint.npz has no re-ranker confidences; gate v3 cannot be applied')
    v1 = v1_rule(J, True)
    lsf = {}
    for i in range(len(J['gid'])):
        k = (int(J['gid'][i]), int(J['role'][i]))
        lsf[k] = dict(v3=(int(J['k0'][i]), int(J['k1'][i])), v1=(int(J['v1_k0'][i]), int(J['v1_k1'][i])),
                      conf=float(J['conf'][i]), v3_pass=bool(J['conf'][i] >= V3_THRESHOLD), v1_pass=bool(v1[i]))
    pitch = {(int(r[0]), int(r[1])): int(r[2]) for r in np.load(hidden/'pitch.npy')}
    gain = {(int(r[0]), int(r[1])): int(r[2]) for r in np.load(hidden/'gain.npy')}
    for name, d in (('pitch.npy', pitch), ('gain.npy', gain)):
        if d and max(g for g, _ in d) >= n_live:
            raise SystemExit(f'{hidden}/{name} has group ids past the {n_live} live groups of this keyed output')
    return lsf, pitch, gain, model_sha


def solved_words(K, lsf, pitch, gain, gate):
    """Per live group (G, 60, 33): every solved role-2/3 ACELP word and role 1 with its gain bits,
    built by syn_listen.stream('solver_all_p_g') with the gate's pick (v1 pick for gate v1, else v3's).
    Copy sources (frozen in syn_listen.stream, kept for bit-exactness): a role-2 word starts from the
    role-1 fill word before it (j5-j10 copied from role 0, plus role 1's gain bits when it has a gain
    key); a role-3 word starts from the role-0 word after it, except at slot 59, where it starts from
    itself, so its unkeyed masked bytes stay ciphertext. Clear bytes are the word's own. A role-2/3 word
    therefore never depends on whether another role-2/3 word was accepted, so selecting words per slot
    afterwards gives the same words as stream('solver_p_g') with that gate's accept flags."""
    from hidden_listen import live_groups
    from syn_listen import stream
    sel, plain, cipher, _ = live_groups(K['counters'], K['du'], K['present'], K['ks16'], K['accepted'])
    pick = 'v1' if gate == 'v1' else 'v3'
    keys = {k: v[pick] + (True,) for k, v in lsf.items()}
    f, _ = stream(plain, 'solver_all_p_g', keys, cipher, pitch, gain)
    return sel, f.reshape(len(sel), 60, 33)


def schedule(K, cfg, lsf=None, pitch=None, gain=None):
    """Decide every slot; returns frames, keep and the per-slot decision rows."""
    counters, du, present, accepted = K['counters'], K['du'], K['present'], K['accepted']
    first, frames0, keep0 = K['first'], K['frames0'], K['keep0']
    lsf, pitch, gain = lsf or {}, pitch or {}, gain or {}
    solved_gain = set(gain)          # the decision log records every solved gain key, used or not
    if not cfg.use_role1_gain:
        # role 1's gain key would otherwise also reach role-2 words through their role-1 template
        gain = {k: v for k, v in gain.items() if k[1] != 1}
    need_solved = bool(lsf or gain)
    live_index = {}
    F = None
    if need_solved:
        sel, F = solved_words(K, lsf, pitch, gain, cfg.gate)
        live_index = {int(g): i for i, g in enumerate(sel)}
    frames, keep = frames0.copy(), np.zeros(len(keep0), bool)
    index = {int(c): i for i, c in enumerate(counters)}
    rows = []
    for c in range(first, int(counters[-1]) + 1):
        base = (c - first)*60
        i = index.get(c)
        if i is None:
            modes = np.full(60, -1)
            on = np.zeros(60, bool)
        else:
            modes, _ = words(du[i])
            on = np.repeat(present[i], 20)
        li = live_index.get(i) if i is not None else None
        for s in range(60):
            role = s % 4
            mode = int(modes[s])
            cls = mode_class(mode) if on[s] else ''      # not received: no mode byte
            info = lsf.get((li, role), {}) if li is not None else {}
            ev = Evidence(received=bool(on[s]), keyed=bool(i is not None and accepted[i]),
                          prev_received=bool(s > 0 and on[s-1]), live=li is not None,
                          lsf_solved=bool(info), v1_pass=info.get('v1_pass', False),
                          v3_pass=info.get('v3_pass', False),
                          gain_solved=li is not None and (li, role) in solved_gain)
            t, why = decide(role, cls, ev, cfg)
            n = base + s
            if t == EXACT:
                frames[n], keep[n] = frames0[n], True
            elif t == FILL:
                frames[n] = F[li, s] if why == 'role1_fill_gain' else frames0[n]
                keep[n] = True
            elif t == SOLVED:
                frames[n], keep[n] = F[li, s], True
            rows.append((n, round(n/50, 2), c, role, f'{mode:02x}' if on[s] else '', cls, int(ev.received),
                         int(ev.keyed), int(ev.live), int(ev.lsf_solved), int(ev.v1_pass),
                         '' if not info else f"{info['conf']:.4f}", int(ev.gain_solved), t, why))
    return frames, keep, rows


COLUMNS = ('slot', 't_s', 'counter', 'role', 'mode', 'mode_class', 'received', 'keyed', 'live',
           'lsf_solved', 'v1_pass', 'v3_conf', 'gain_solved', 'treatment', 'reason')


def summarize(rows):
    t = Counter(r[13] for r in rows)
    by_reason = Counter(r[14] for r in rows)
    table = Counter((r[3], r[5], r[13]) for r in rows if r[6])
    out = dict(slots=len(rows), treatments={k: t.get(k, 0) for k in TREATMENTS},
               reasons=dict(sorted(by_reason.items())), received_slots=sum(r[6] for r in rows),
               by_role_class={},
               by_role_class_note='received slots only (received or not, every slot is in treatments)')
    for (role, cls, tr), n in sorted(table.items()):
        out['by_role_class'].setdefault(f'role{role}', {}).setdefault(cls, {})[tr] = n
    return out


def write_outputs(out, frames, keep, rows, rate, decoder):
    out = Path(out)
    stream_path = out/'scheduled.192'
    write_g192(stream_path, frames, keep)
    pcm = decode(stream_path, out/'scheduled.wav', rate, decoder)
    with open(out/'decisions.csv', 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(COLUMNS)
        w.writerows(rows)
    return dict(stream_sha256=sha256(stream_path), pcm_sha256=hashlib.sha256(pcm.tobytes()).hexdigest(),
                kept_slots=int(keep.sum()))


def keyed_from_input(a, out):
    """Return a keyed_listen.py output directory, running keyed_listen.py if needed."""
    if a.keyed:
        return Path(a.keyed)
    keyed = out/'keyed'
    py = sys.executable
    if a.transport:
        # one --transport: keyed_listen.py as before; two or more: keyed_listen.py merges them into
        # keyed/merged-transport and its report.json['transport'] points there (load_keyed reads it)
        cmd = [py, str(ROOT/'scripts/keyed_listen.py')]
        for t in a.transport:
            cmd += ['--transport', str(Path(t).resolve())]
        cmd.append(str(keyed))
    elif a.sample_rate is None and a.offset_hz is None:
        cmd = [py, str(ROOT/'scripts/keyed_listen.py'), str(Path(a.recording).resolve()), str(keyed)]
    else:
        # keyed_listen.py hands --sample-rate to receive_drm_iq.py as a float ('12000.0'), which that
        # script's int parser rejects; run the receiver here with the same arguments, then --transport.
        rx = out/'rx'
        cmd = [py, str(ROOT/'scripts/receive_drm_iq.py'), str(Path(a.recording).resolve()), str(rx)]
        if a.sample_rate is not None:
            cmd += ['--sample-rate', str(int(a.sample_rate)) if float(a.sample_rate).is_integer() else str(a.sample_rate)]
        if a.offset_hz:
            cmd += ['--offset-hz', str(a.offset_hz)]
        subprocess.run(cmd, check=True)
        cmd = [py, str(ROOT/'scripts/keyed_listen.py'), '--transport', str((rx/'transport').resolve()), str(keyed)]
    with open(out/'keyed.log', 'w') as fh:
        subprocess.run(cmd, check=True, stdout=fh, stderr=subprocess.STDOUT)
    return keyed


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=sys.modules['__main__'].__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('recording', nargs='?', help='IQ recording (runs keyed_listen.py)')
    ap.add_argument('out')
    src = ap.add_mutually_exclusive_group()
    src.add_argument('--keyed', help='existing keyed_listen.py output directory')
    src.add_argument('--transport', action='append', metavar='DIR',
                     help='existing receive_drm_iq.py transport directory; give it two or more times to '
                          "merge several receivers' transports (keyed_listen.py --transport A --transport B)")
    ap.add_argument('--sample-rate', type=float)
    ap.add_argument('--offset-hz', type=float)
    ap.add_argument('--gate', choices=('none', 'v1', 'v3', 'all'), default='v3',
                    help='accept rule for solved roles 2-3 (default v3; see DESIGN.md)')
    ap.add_argument('--role1-gain', choices=('auto', 'on', 'off'), default='auto',
                    help="role 1's solved gain bits (auto: on unless --gate none); off also keeps them out "
                         "of role-2 solved words, which start from the role-1 word")
    ap.add_argument('--hidden', help='existing hidden_listen_v2.py output on the same keyed stream '
                                     '(joint.npz, pitch.npy, gain.npy); otherwise the solvers are run')
    ap.add_argument('--model', default=str(V3_MODEL),
                    help='re-ranker model (default: the frozen v3 model); with --hidden, the model the '
                         'hidden run must have used')
    ap.add_argument('--python', default='python3', help='interpreter for the solvers (see the runbook)')
    ap.add_argument('--rate', type=int, default=32, choices=(8, 16, 32, 48))
    ap.add_argument('--decoder', default=str(DECODER))
    a = ap.parse_args(argv)
    if not (a.recording or a.keyed or a.transport):
        ap.error('give a recording, --keyed or --transport')
    if a.transport and len({Path(t).resolve() for t in a.transport}) != len(a.transport):
        # keyed_listen.py refuses it too, but only after this script has made OUT and started the child
        ap.error('--transport names the same directory twice')
    cfg = Config(gate=a.gate, role1_gain=None if a.role1_gain == 'auto' else a.role1_gain == 'on')
    need_solvers = cfg.gate != 'none' or cfg.use_role1_gain
    if a.hidden and not need_solvers:
        print(f'warning: --hidden {a.hidden} is ignored: --gate none with role-1 gain off uses no solver output',
              file=sys.stderr)
    if need_solvers:
        model = Path(a.model)
        if not model.is_file():
            raise SystemExit(f're-ranker model {model} not found (restore it with restore_handoff.sh)')
        if model.resolve() == V3_MODEL.resolve() and sha256(model) != V3_MODEL_SHA256:
            raise SystemExit(f'{model} does not hash to the frozen v3 model ({V3_MODEL_SHA256[:12]}...)')
        if sha256(model) != V3_MODEL_SHA256:
            print(f'warning: --model {model} is not the frozen v3 model', file=sys.stderr)
    out = Path(a.out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise SystemExit(f'{out} exists and is not an empty directory')
    out.mkdir(parents=True, exist_ok=True)      # created after the input checks; an empty one is reused
    keyed = keyed_from_input(a, out)
    K = load_keyed(keyed)
    probe = out/'keyed-check.192'
    write_g192(probe, K['frames0'], K['keep0'])
    keyed_sha = sha256(probe)
    probe.unlink()
    if keyed_sha != K['rep']['stream_sha256']:
        raise SystemExit('rebuilt keyed stream differs from keyed_listen.py output')
    lsf = pitch = gain = None
    solver_src = model_sha = None
    if need_solvers:
        hidden = Path(a.hidden) if a.hidden else out/'hidden'
        if not a.hidden:
            run_hidden(keyed, hidden, a.model, a.python)
        from hidden_listen import live_groups
        n_live = len(live_groups(K['counters'], K['du'], K['present'], K['ks16'], K['accepted'])[0])
        lsf, pitch, gain, model_sha = load_solvers(hidden, keyed_sha, a.model, cfg.gate, n_live)
        solver_src = str(hidden)
    frames, keep, rows = schedule(K, cfg, lsf, pitch, gain)
    res = write_outputs(out, frames, keep, rows, a.rate, a.decoder)
    report = dict(keyed=str(keyed), keyed_stream_sha256=keyed_sha, solvers=solver_src,
                  model_sha256=model_sha, gate=cfg.gate,
                  role1_gain=cfg.use_role1_gain, v3_threshold=V3_THRESHOLD, rate_khz=a.rate,
                  first_counter=K['first'], **res, summary=summarize(rows),
                  note='Integration output, development data only. Only exact words are known to be right; '
                       'solved words are accepted by the gate, not verified; fill and concealment are estimates.')
    if 'merge' in K['rep']:                     # a multi-receiver keyed run: carry its merge provenance
        report['transport_merge'] = K['rep']['merge']
    (out/'report.json').write_text(json.dumps(report, indent=1) + '\n')
    s = report['summary']
    print(json.dumps(dict(gate=cfg.gate, role1_gain=cfg.use_role1_gain, treatments=s['treatments'],
                          kept_slots=res['kept_slots'], stream_sha256=res['stream_sha256']), indent=1))
    return report
