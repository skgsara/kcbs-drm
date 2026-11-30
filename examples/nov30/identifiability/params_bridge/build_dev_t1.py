"""Rebuild the DEV T1 task file (dev.T1.inputs.npz format) from the two DEV captures only.

    python examples/nov30/identifiability/params_bridge/build_dev_t1.py [--workers 2] [--skip-decoder-check]

Nothing sealed is read: only the DEV Capture records of scripts/build_mask_benchmark.py
(nov25-0448+0457-3205-hik, nov25-1246-6140-merged), their sf dumps in contrib/kcbsdrm/reference/ and
their key archives in contrib/kcbsdrm/keys/.  build_mask_benchmark's 'real' step is a loop over ALL captures
(TEST included), and its 'tasks' / 'synthetic' / 'all' steps write sealed truth, so none of them is called.
This script repeats the per-capture body of build_real() for the DEV captures and then build_tasks()'s
concatenation and task_view() for dev.T1, calling the builder's own functions:
  assemble_capture (salvage), review (CRC recheck / repeat check -> strict), carousel_period,
  carousel_copy_check, build_traced_decoder + role0_flag_check (decoder label check), task_view.
Label rule (protocol): labelled = all 16 crc_supported bytes, not contradicted by a carousel copy, and no
decoder flag on the role-0 frames.  The resulting drop list is compared with the registered one in
examples/nov28/blind-mask-benchmark/split.json, and the outputs' content SHA-256 (build_mask_benchmark.
npz_content_sha256) with the registered content hashes of real/<capture>.npz and tasks/dev.T1.*.npz.
--skip-decoder-check takes the decoder-flag drops from split.json instead of re-running the decoder.

Writes work/a2/params/dev/{real/<capture>.npz, dev.T1.inputs.npz, dev.T1.truth.npz, receipt.json}.
dev.T1.truth.npz holds DEV labels (role-1 j0..4) for the DEV sanity check only; it is never given to params.
"""
import argparse
from collections import Counter
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np

from common import DEV_DIR, ROOT, mp  # noqa: F401  (mp import puts scripts/ on sys.path)
import build_mask_benchmark as bmb  # noqa: E402

SPLIT_JSON = ROOT/'examples/nov28/blind-mask-benchmark/split.json'
MAX_LABEL_FLAGS = 0          # builder default (--max-label-flags 0): any flag drops the label


def registered():
    sj = json.loads(SPLIT_JSON.read_text())
    caps = {c['id']: c for c in sj['splits']['dev']['captures']}
    return sj, caps


def build_capture(capture, out, binary, workers, reg, skip_decoder):
    """Per-capture body of bmb.build_real (DEV only).  Returns (arrays dict, info dict)."""
    salvage_dir = out/'salvage'/capture.id
    if salvage_dir.exists():
        shutil.rmtree(salvage_dir)
    counters, frames, present, units, complete, salvage_report = bmb.assemble_capture(capture, salvage_dir)
    n = len(counters)
    label = np.full((n, bmb.MASK_BYTES), -1, np.int16)
    source = np.zeros((n, bmb.MASK_BYTES), np.int8)
    label[:, bmb.CLEAR_INDEX] = 0
    source[:, bmb.CLEAR_INDEX] = bmb.CLEAR
    crc_recheck = np.zeros((n, 16), bool)
    repeat_ok = np.zeros((n, 16), bool)
    copy_compared = np.zeros(n, bool)
    copy_confirmed = np.zeros(n, bool)
    copy_contradicted = np.zeros(n, bool)
    index = {int(c): i for i, c in enumerate(counters)}
    with np.load(ROOT/capture.keys) as k:
        kc, ks, sup = k['counters'].astype(np.int64), k['ks'].copy(), k['crc_supported'].copy()
    order = np.argsort(kc)
    kc, ks, sup = kc[order], ks[order], sup[order]
    period = bmb.carousel_period(kc, ks, sup, units['counters'], units['phases'], units['du'])
    checked0, _ = bmb.review(kc, ks, sup, units['counters'], units['phases'], units['du'], 0)
    checked1, _ = bmb.review(kc, ks, sup, units['counters'], units['phases'], units['du'], period['period'])
    copy = bmb.carousel_copy_check(kc, ks, sup, units['counters'], units['phases'], units['du'], period['period'])
    for row, (c, key, s, a, b) in enumerate(zip(kc, ks, sup, checked0, checked1)):
        i = index.get(int(c))
        if i is None:
            continue
        label[i, :16] = np.where(s, key.astype(np.int16), -1)
        source[i, :16] = np.where(s, bmb.TEXT_CRC, bmb.UNKNOWN)
        crc_recheck[i], repeat_ok[i] = a, b
        copy_compared[i] = copy['compared'][row]
        copy_confirmed[i] = copy['confirmed16'][row]
        copy_contradicted[i] = copy['contradicted'][row]
    full = (source[:, :16] == bmb.TEXT_CRC).all(axis=1)
    cand = np.flatnonzero(full)
    supplied = np.full(n, -1, np.int16)
    flag_label = np.full(n, -1, np.int16)
    flag_control = np.full(n, -1, np.int16)
    control_counter = np.zeros(n, np.int64)
    reg_lc = reg['label_check']
    if skip_decoder:
        reg_flag = {c for c, f in zip(reg_lc['dropped_counters'], reg_lc['dropped_label_flags']) if f > 0}
        flagged = np.isin(counters.astype(np.int64), list(reg_flag))
        flag_label[cand] = np.where(flagged[cand], 1, 0)
    else:
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            s, f, g, ctrl = bmb.role0_flag_check(binary, frames[cand], present[cand], label[cand], Path(tmp),
                                                 workers)
        supplied[cand], flag_label[cand], flag_control[cand] = s, f, g
        control_counter[cand] = counters[cand][ctrl]
    dropped_flags = full & (flag_label >= MAX_LABEL_FLAGS + 1)
    dropped_copy = full & copy_contradicted
    dropped = dropped_flags | dropped_copy
    labelled = full & ~dropped
    strict = labelled & crc_recheck.all(axis=1) & repeat_ok.all(axis=1)
    status = np.where(labelled, 'labelled', np.where(dropped_copy, 'dropped_copy_contradiction', np.where(
        dropped, 'dropped_decoder_flags', np.where((source[:, :16] != bmb.UNKNOWN).any(axis=1), 'partial_key', 'no_key'))))
    label[dropped, :bmb.CLEAR_INDEX] = -1
    source[dropped, :bmb.CLEAR_INDEX] = bmb.UNKNOWN
    run_id = bmb.runs_of(counters)
    arrays = dict(format=bmb.FORMAT, capture=capture.id, split=capture.split,
                  group_id=np.array([f'{capture.id}:{int(c)}' for c in counters]), counters=counters,
                  frames=frames, present=present, mask_label=label, mask_source=source,
                  labelled=labelled, strict=strict, label_status=status, run_id=run_id,
                  crc_recheck16=crc_recheck, repeat_confirmed16=repeat_ok, check_supplied=supplied,
                  check_label_flags=flag_label, check_control_flags=flag_control,
                  check_control_counter=control_counter, check_copy_compared=copy_compared,
                  check_copy_confirmed16=copy_confirmed, check_copy_contradicted=copy_contradicted)
    dropped_counters = [int(c) for c in counters[dropped]]
    info = dict(id=capture.id, groups=n, labelled=int(labelled.sum()), strict=int(strict.sum()),
                status=dict(Counter(status.tolist())), carousel=period,
                decoder_check='registered drop list (skipped)' if skip_decoder else 'rerun',
                label_flagged_frames=int(flag_label[cand].clip(0).sum()),
                control_flagged_frames=int(flag_control[cand].clip(0).sum()) if not skip_decoder else None,
                dropped_counters=dropped_counters,
                dropped_copy=[int(c) for c in counters[dropped_copy]],
                dropped_flags=[int(c) for c in counters[dropped_flags]],
                registered=dict(groups=reg['groups'], labelled=reg['labelled'], strict=reg['strict'],
                                dropped_counters=reg_lc['dropped_counters'],
                                copy_contradicted=reg_lc['copy_contradicted_counters'],
                                label_flagged_frames=reg_lc['label_flagged_frames'],
                                control_flagged_frames=reg_lc['control_flagged_frames']),
                drops_match_registered=sorted(dropped_counters) == sorted(reg_lc['dropped_counters']),
                copy_drops_match_registered=sorted(int(c) for c in counters[dropped_copy]) ==
                sorted(reg_lc['copy_contradicted_counters']))
    return arrays, info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--skip-decoder-check', action='store_true')
    a = ap.parse_args()
    out = DEV_DIR
    (out/'real').mkdir(parents=True, exist_ok=True)
    sj, reg = registered()
    dev = [c for c in bmb.CAPTURES if c.split == 'dev']
    assert [c.id for c in dev] == ['nov25-0448+0457-3205-hik', 'nov25-1246-6140-merged']
    binary = None
    if not a.skip_decoder_check:
        tool = out/'tools/evs_dec_traced'
        if (tool/'build.json').exists() and (tool/'EVS_dec_traced').exists():
            binary = tool/'EVS_dec_traced'
        else:
            if tool.exists():
                shutil.rmtree(tool)
            binary, _ = bmb.build_traced_decoder(tool)
    receipt = dict(captures=[], registered_split_json=str(SPLIT_JSON.relative_to(ROOT)))
    parts = []
    for capture in dev:
        arrays, info = build_capture(capture, out, binary, a.workers, reg[capture.id], a.skip_decoder_check)
        path = out/'real'/f'{capture.id}.npz'
        np.savez_compressed(path, **arrays)
        info['content_sha256'] = bmb.npz_content_sha256(path)
        info['registered_content_sha256'] = reg[capture.id]['output']['content_sha256']
        info['content_matches_registered'] = info['content_sha256'] == info['registered_content_sha256']
        receipt['captures'].append(info)
        print(json.dumps({k: v for k, v in info.items() if k not in ('carousel',)}), flush=True)
        parts.append(dict(np.load(path, allow_pickle=False)))
    # build_tasks() for split 'dev', task T1
    cat = {k: np.concatenate([p[k] for p in parts]) for k in
           ('group_id', 'counters', 'frames', 'present', 'mask_label', 'mask_source', 'labelled', 'strict')}
    cat['capture'] = np.concatenate([np.full(len(p['group_id']), str(p['capture'])) for p in parts])
    offsets = np.cumsum([0] + [int(p['run_id'].max()) + 1 for p in parts[:-1]])
    cat['run_id'] = np.concatenate([p['run_id'] + o for p, o in zip(parts, offsets)]).astype(np.int32)
    known, target = bmb.task_view(cat['mask_label'], cat['mask_source'], cat['labelled'], cat['present'], 'T1')
    inputs, truth = out/'dev.T1.inputs.npz', out/'dev.T1.truth.npz'
    np.savez_compressed(inputs, format=bmb.FORMAT, split='dev', task='T1', group_id=cat['group_id'],
                        capture=cat['capture'], counters=cat['counters'], run_id=cat['run_id'],
                        frames=cat['frames'], present=cat['present'], known=known, target=target,
                        labelled=cat['labelled'])
    np.savez_compressed(truth, format=bmb.FORMAT, split='dev', task='T1', group_id=cat['group_id'],
                        capture=cat['capture'], target=target,
                        truth=np.where(target, cat['mask_label'], -1).astype(np.int16),
                        truth_source=np.where(target, cat['mask_source'], 0).astype(np.int8),
                        strict=cat['strict'])
    tf = sj['task_files']['dev.T1']
    receipt['dev.T1'] = dict(
        groups=int(len(target)), target_groups=int(target.any(axis=1).sum()), items=int(target.sum()),
        strict_items=int((target & cat['strict'][:, None]).sum()),
        registered=dict(groups=tf['groups'], target_groups=tf['target_groups'], items=tf['items'],
                        strict_items=tf['strict_items']),
        inputs_content_sha256=bmb.npz_content_sha256(inputs),
        inputs_registered_content_sha256=tf['inputs']['content_sha256'],
        truth_content_sha256=bmb.npz_content_sha256(truth),
        truth_registered_content_sha256=tf['truth']['content_sha256'])
    receipt['dev.T1']['inputs_match_registered'] = (receipt['dev.T1']['inputs_content_sha256'] ==
                                                    receipt['dev.T1']['inputs_registered_content_sha256'])
    receipt['dev.T1']['truth_match_registered'] = (receipt['dev.T1']['truth_content_sha256'] ==
                                                   receipt['dev.T1']['truth_registered_content_sha256'])
    print(json.dumps(receipt['dev.T1'], indent=1), flush=True)
    (out/'receipt.json').write_text(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
