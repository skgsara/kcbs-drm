#!/usr/bin/env python3
"""LISTEN session generator (LISTEN-SESSION-SPEC.md), entry point.

    listen_session.py select --out-root OUTROOT --work WORK_SESSION_DIR [--repo-root R] [--custody PATH]
                             [--session-manifest P] [--listen-manifest P] [--blocks-dir D]

Phase `select` (6.9 steps 1, 2, 4 and 5; this file): reads the replay interface (section 2), makes pass 1 (eligible windows, ranking,
allocation, pool, flo_index, span origin), prints the allocation, and, once the render phase (6.9 step 3) has measured every chosen
and pool window, applies the two mechanical replacements, prints n_best and writes selection.json (under WORK/_internal/, untracked)
and custody.json. The phases render, kit and score are later additions: they register themselves in PHASES.

The render phase is not part of this build. run_select takes its result through the argument `measure`, a callable
measure(pass1, inputs) -> m1lib.listen_select.Measurements (one WindowMeasure per chosen and pool window, the solved counts per
span, the render_log); without it the command stops after pass 1 with exit code 5 (nothing is written). Exit codes (the spec names
none: spec issue): 0 done, 2 refusal of a run-level input check (2.2) or a failed build check, 3 internal error, 4 NOT_MEASURED
(total below N_BUILD_MIN in pass 1 or after the last replacement, B18), 5 pass 1 done, render phase not available.

Importing this module has no side effects.
"""
import argparse
import sys
from pathlib import Path

from m1lib import contract
from m1lib import listen_constants as K
from m1lib import listen_inputs as LI
from m1lib import listen_pins as LP
from m1lib import listen_render as LR
from m1lib import listen_select as LS

HERE = Path(__file__).resolve().parent
DEFAULT_REPO_ROOT = HERE.parents[2]


def _fmt(detail):
    import json
    return json.dumps(detail, sort_keys=True, default=str)


def input_lines(inputs):
    """What the input stage prints: HEAD, the manifests read, the per-frequency n of m blocks measured, every refused frequency-block with its
    reasons, the stored-rescue anomalies, and mixed_receiver_all per (block, frequency) (2.2 item 1, 2.4, B15)."""
    L = ['inputs: HEAD %s, session-manifest.json %s, listen-manifest.json %s, analysis spec %s'
         % (inputs.head, inputs.session_manifest_sha256, inputs.listen_manifest_sha256, inputs.analysis_spec_sha256)]
    for khz, e in inputs.n_of_m().items():
        L.append('frequency %d kHz: %d of %d blocks measured' % (khz, e['n'], e['m']))
    for fb in inputs.refused():
        L.append('refused frequency-block %s %d kHz: %s %s' % (fb.block_id, fb.frequency_khz, ','.join(fb.reasons), _fmt(fb.detail)))
    for fb in inputs.freq_blocks:
        if fb.absent:
            L.append('not recorded: %s %d kHz (report.json has no entry)' % (fb.block_id, fb.frequency_khz))
    for fb in inputs.freq_blocks:
        if fb.measured:
            m = fb.mixed_receiver_all
            L.append('mixed_receiver_all %s %d kHz: %d of %d complete_in groups' % (fb.block_id, fb.frequency_khz, m['mixed_receiver'],
                                                                                     m['complete_in']))
            if fb.detail.get('anomalies'):
                L.append('anomalies %s %d kHz: %s' % (fb.block_id, fb.frequency_khz, _fmt(fb.detail['anomalies'])))
    return L


def replacement_lines(final):
    L = []
    for e in final.excerpts:
        if e.reason is not None:
            L.append('replacement: %s programme %d c0 %d replaces c0 %d (%s)' % (e.id, e.prog_index, e.window.c0, e.replaced_c0, e.reason))
    return L


def run_select(repo_root, out_root, work_dir, custody_path=None, *, session_manifest=None, listen_manifest=None, blocks_dir=None,
               measure=None, out=print, pins_digest=None, git=None, render=False, jobs=1,
               allow_unpinned_wrapper=False, driver_python=None, solver_python=None, probe_fn=None,
               utc_now=None, solver_runner=None, decoder_fn=None, estimator_fn=None,
               extra_closure_allowed=(), free_bytes_fn=None):
    """Phase select (or select+render when render=True). Returns the exit code."""
    repo_root = Path(repo_root)
    out('LISTEN generator, phase %s (%s)' % ('render' if render else 'select', K.SPEC_NAME))
    for line in K.constants_lines() + LP.extra_constants_lines():
        out(line)
    pins_report = None
    try:
        git = git or LI.GitView(repo_root)
        spec_sha = LI.listen_spec_sha256(git, repo_root)
        if render and measure is None:
            LP.check_no_tracked_audio(repo_root)
            LP.check_free_space(work_dir, free_bytes_fn=free_bytes_fn)
            pins_report = LP.verify_all_pins(
                repo_root, require_wrapper_pin=not allow_unpinned_wrapper,
                driver_python=driver_python, solver_python=solver_python, probe_fn=probe_fn,
            )
            for pline in LP.pins_lines(pins_report):
                out(pline)
            if pins_digest is None:
                pins_digest = pins_report.pins_digest
        inputs = LI.read_inputs(repo_root, out_root, session_manifest, listen_manifest, blocks_dir, git)
        b16 = LP.check_b16_start(repo_root, git=git, listen_manifest_path=listen_manifest)
    except (contract.Refusal, LS.BuildCheckFailed) as r:
        if isinstance(r, LS.BuildCheckFailed):
            out(str(r))
        else:
            out('REFUSED (run level) %s %s' % (','.join(r.reasons), _fmt(r.detail)))
        out('nothing is written for the owner')
        return K.EXIT_REFUSAL
    out('spec sha256 (LISTEN-SESSION-SPEC.md at HEAD): %s' % spec_sha)
    out(b16.message)
    for line in input_lines(inputs):
        out(line)
    p1 = LS.run_pass1(inputs)
    for line in LS.allocation_lines(p1):
        out(line)
    try:
        LS.check_pass1(p1)
    except LS.NotMeasured as e:
        out(str(e))
        out('CONDITION2_LISTEN reads "not measured on this capture"; nothing is written for the owner')
        return K.EXIT_NOT_MEASURED
    if measure is None:
        if not render:
            out('phase render (6.9 step 3) is not available in this build: pass 1 is complete, nothing is written')
            return K.EXIT_NO_RENDER
        low_s, high_s = LR.estimate_build_budget_s(p1)
        out('render budget estimate (7.4, 1 core): %.1f s to %.1f s (jobs=%d)' % (low_s, high_s, int(jobs)))
        measure = LR.make_measure_hook(
            repo_root, out_root, work_dir, pins_report,
            jobs=jobs, utc_now=utc_now, solver_runner=solver_runner,
            decoder_fn=decoder_fn, estimator_fn=estimator_fn,
            allow_unpinned_wrapper=allow_unpinned_wrapper,
            extra_closure_allowed=extra_closure_allowed,
        )
    try:
        meas = measure(p1, inputs)
    except (contract.Refusal, LS.BuildCheckFailed) as r:
        if isinstance(r, LS.BuildCheckFailed):
            out(str(r))
        else:
            out('REFUSED (run level) %s %s' % (','.join(r.reasons), _fmt(r.detail)))
        out('nothing is written for the owner')
        return K.EXIT_REFUSAL
    except Exception as e:
        if type(e).__name__ == 'WrapperRefusal' and hasattr(e, 'reasons'):
            out('REFUSED (run level) %s %s' % (','.join(e.reasons), _fmt(getattr(e, 'detail', {}))))
            out('nothing is written for the owner')
            return K.EXIT_REFUSAL
        raise
    try:
        final = LS.finish_selection(p1, meas)
    except LS.NotMeasured as e:
        out(str(e))
        out('CONDITION2_LISTEN reads "not measured on this capture"; nothing is written for the owner')
        return K.EXIT_NOT_MEASURED
    for line in replacement_lines(final):
        out(line)
    out('final selection: %d excerpts%s, %d programmes' % (final.total, ' (SUPPLEMENTARY: fewer than N_EX = %d)' % K.N_EX if final.supplementary
                                                         else '', len(p1.used)))
    out('n_best = %d (non-null excerpts of C_TESTED programmes)' % final.n_best)
    line = LS.n_best_line(final.n_best)
    if line:
        out(line)
    if not K.check_n_c_min():
        out('build check B15 failed: N_C_MIN differs from the table of section 6')
        return K.EXIT_REFUSAL
    doc = LS.selection_document(p1, final, inputs, spec_sha, pins_digest, meas)
    try:
        LS.check_b1(doc, out_root)
        LP.check_b16_render_log(b16, final.render_log)
    except LS.BuildCheckFailed as e:
        out(str(e))
        out('nothing is written for the owner')
        return K.EXIT_REFUSAL
    work = Path(work_dir) / '_internal'
    work.mkdir(parents=True, exist_ok=True)
    sel_bytes = LS.selection_bytes(doc)
    (work / 'selection.json').write_bytes(sel_bytes)
    (work / 'render_log.json').write_bytes(LS.render_log_bytes(final.render_log))
    sel_sha = contract.sha256_bytes(sel_bytes)
    custody = Path(custody_path) if custody_path else repo_root / K.CUSTODY_REL
    custody.parent.mkdir(parents=True, exist_ok=True)
    custody.write_bytes(contract.dumps_json(LS.custody_record(sel_sha, spec_sha, inputs.head, final.render_log)).encode('ascii'))
    out('selection.json sha256: %s' % sel_sha)
    out('written: %s, %s; custody: %s (commit custody.json before phase kit: B16 part c)' % (work / 'selection.json',
                                                                                              work / 'render_log.json', custody))
    return K.EXIT_OK


# ----------------------------------------------------------------------------------------------------------------
# entry point
# ----------------------------------------------------------------------------------------------------------------
def _common_select_args(ap):
    ap.add_argument('--out-root', required=True, help='OUTROOT: the replay output tree, OUTROOT/<block_id>/report.json and files')
    ap.add_argument('--work', required=True, help='the session work directory (untracked): selection.json goes to WORK/_internal/')
    ap.add_argument('--repo-root', default=str(DEFAULT_REPO_ROOT))
    ap.add_argument('--custody', default=None, help='custody.json path (default: results/listen/custody.json of the repository)')
    ap.add_argument('--session-manifest', default=None)
    ap.add_argument('--listen-manifest', default=None)
    ap.add_argument('--blocks-dir', default=None)
    ap.add_argument('--jobs', type=int, choices=(1, 2), default=1)
    ap.add_argument('--allow-unpinned-wrapper', action='store_true')
    ap.add_argument('--driver-python', default=None)
    ap.add_argument('--solver-python', default=None)


def _args_select(ap):
    _common_select_args(ap)
    ap.add_argument('--render', action='store_true', help='run phase render (6.9 step 3) after pass 1')


def _args_render(ap):
    _common_select_args(ap)


def _run_select_args(a, measure=None, out=print, **extra):
    return run_select(
        a.repo_root, a.out_root, a.work, a.custody,
        session_manifest=a.session_manifest, listen_manifest=a.listen_manifest,
        blocks_dir=a.blocks_dir, measure=measure, out=out, render=bool(getattr(a, 'render', False)),
        jobs=int(getattr(a, 'jobs', 1)), allow_unpinned_wrapper=bool(getattr(a, 'allow_unpinned_wrapper', False)),
        driver_python=getattr(a, 'driver_python', None), solver_python=getattr(a, 'solver_python', None),
        **extra,
    )


def _run_render_args(a, measure=None, out=print, **extra):
    return run_select(
        a.repo_root, a.out_root, a.work, a.custody,
        session_manifest=a.session_manifest, listen_manifest=a.listen_manifest,
        blocks_dir=a.blocks_dir, measure=measure, out=out, render=True,
        jobs=int(getattr(a, 'jobs', 1)), allow_unpinned_wrapper=bool(getattr(a, 'allow_unpinned_wrapper', False)),
        driver_python=getattr(a, 'driver_python', None), solver_python=getattr(a, 'solver_python', None),
        **extra,
    )


PHASES = {
    'select': (_args_select, _run_select_args),
    'render': (_args_render, _run_render_args),
}


def main(argv=None, measure=None, out=print, **extra):
    ap = argparse.ArgumentParser(prog='listen_session.py', description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='phase', required=True)
    for name, (add_args, _) in PHASES.items():
        add_args(sub.add_parser(name))
    a = ap.parse_args(argv)
    try:
        return PHASES[a.phase][1](a, measure=measure, out=out, **extra)
    except Exception as e:  # an internal error is not a refusal: exit 3 with the type and message
        out('INTERNAL ERROR %s: %s' % (type(e).__name__, e))
        return K.EXIT_INTERNAL


if __name__ == '__main__':
    sys.exit(main())
